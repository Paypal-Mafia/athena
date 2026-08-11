import io
from urllib.parse import quote

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MAX_WEEK, MIN_WEEK, Answer, ClassMaterial, Conversation, Question
from .permissions import require_enrollment, require_lineage_enrollment
from .serializers import (
    ArchivedQuestionSerializer,
    ConversationSerializer,
    MaterialDetailSerializer,
    MaterialSummarySerializer,
    MaterialUploadSerializer,
    QuestionCreateSerializer,
    QuestionSerializer,
)
from .services.answer import generate_answer
from .services.material import MaterialError, extract_pages
from .services.summary import summarize


def _my_materials(user, offering):
    """{주차: 내 자료}. 근거를 칠할 자리를 찾는 데 쓴다 — 남의 자료는 들어오지 않는다."""
    return {m.week: m for m in ClassMaterial.objects.filter(
        owner=user, class_offering=offering)}


class ClassQuestionsView(APIView):
    """수강 중인 수업의 질문 목록과 작성."""

    def get(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        questions = (Question.objects
                     .filter(class_offering=offering)
                     .select_related("author", "answer"))
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(questions, request)
        return paginator.get_paginated_response(
            QuestionSerializer(
                page, many=True,
                context={"materials": _my_materials(request.user, offering)},
            ).data
        )

    def post(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        form = QuestionCreateSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        week = form.validated_data["week"]
        conversation = Conversation.for_moment(request.user, offering, week)
        # 이력은 질문을 만들기 **전에** 모은다 — 지금 질문이 자기 이력에 섞이면
        # 모델이 이미 답한 질문으로 취급한다.
        history = conversation.history()

        question = Question.objects.create(
            class_offering=offering,
            author=request.user,
            conversation=conversation,
            week=week,
            content=form.validated_data["content"],
            anchor=form.validated_data.get("anchor"),
        )

        # 이 주차 자료를 올려뒀으면 그 전문을 근거로 삼는다. 없으면 수업 맥락만으로 답한다.
        material = ClassMaterial.material_for(request.user, offering, question.week)
        # 프롬프트에는 열 배치를 살린 판을 싣는다 — 표가 표로 남아야 모델이 어느 값이
        # 어느 작업인지 읽는다. 근거 하이라이트는 계속 page_map() 기준이다.
        pages = material.layout_map() if material else None
        verify_pages = material.page_map() if material else None
        # 이번 주차에서 실패했을 때만 쓰인다. 목록을 넘기는 비용은 쿼리 하나다.
        cross_materials = list(
            ClassMaterial.objects.filter(owner=request.user, class_offering=offering)
            .exclude(week=question.week))

        # 답변 생성이 실패해도 질문은 이미 저장됐다. Answer만 안 생긴다.
        # asker는 학번이다. QNA_FAST_MODEL_USERS에 적힌 계정만 실험 모델을 타게
        # 하는 데 쓰인다 — 목록이 비어 있으면 아무 영향이 없다.
        draft = generate_answer(offering, question.content, question.week, pages,
                                history, verify_pages=verify_pages,
                                anchor=question.anchor,
                                cross_materials=cross_materials,
                                asker=request.user.username)
        if draft:
            Answer.objects.create(
                question=question,
                content=draft["content"],
                evidence_week=draft["evidence_week"],
                evidence_page=draft["evidence_page"],
                evidence_quote=draft["evidence_quote"],
                source=draft["source"],
                web_sources=draft["web_sources"],
            )

        question.refresh_from_db()
        return Response(
            QuestionSerializer(
                question,
                # 근거가 다른 주차일 수 있다(크로스위크). 한 주차만 넘기면
                # 그 경우 spans가 조용히 비고, 옛 화면이 근거를 못 칠한다.
                context={"materials": _my_materials(request.user, offering)},
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ClassMaterialsView(APIView):
    """내가 이 수업에 올린 주차별 강의자료의 목록과 업로드."""

    def get(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        materials = (ClassMaterial.objects
                     .filter(owner=request.user, class_offering=offering)
                     .order_by("week"))
        return Response(MaterialSummarySerializer(materials, many=True).data)

    def post(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        form = MaterialUploadSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        # 스트림은 한 번만 읽는다 — 추출과 저장 모두 이 바이트를 재사용한다.
        # (두 번째로 다시 .read()하면 이미 소진된 스트림이라 빈 값만 온다.)
        uploaded = form.validated_data["file"]
        raw = uploaded.read()

        try:
            pages = extract_pages(io.BytesIO(raw))
            layout_pages = extract_pages(io.BytesIO(raw), mode="layout")
        except MaterialError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        # 같은 주차를 다시 올리면 갈아끼운다. 둘이 남으면 어느 쪽이 근거인지 모호해진다.
        material, _ = ClassMaterial.objects.update_or_create(
            owner=request.user, class_offering=offering, week=form.validated_data["week"],
            defaults={
                "filename": uploaded.name,
                "pages": {str(number): text for number, text in pages.items()},
                "layout_pages": {str(number): text
                                 for number, text in layout_pages.items()},
                "original_pdf": raw,
            },
        )
        return Response(MaterialSummarySerializer(material).data,
                        status=status.HTTP_201_CREATED)


class ClassMaterialDetailView(APIView):
    """뷰어가 그릴 한 주차 자료. 올린 본인에게만 내려간다."""

    def get(self, request, class_id, week):
        offering = require_enrollment(request.user, class_id)
        material = ClassMaterial.material_for(request.user, offering, week)
        if material is None:
            raise Http404("올린 자료가 없습니다.")
        return Response(MaterialDetailSerializer(material).data)


class ClassMaterialFileView(APIView):
    """원본 PDF를 그대로 내려준다. 올린 본인에게만 — 텍스트 라우트와 같은 경계."""

    def get(self, request, class_id, week):
        offering = require_enrollment(request.user, class_id)
        material = ClassMaterial.material_for(request.user, offering, week)
        if material is None or material.original_pdf is None:
            raise Http404("저장된 원본이 없습니다.")

        # 한글 파일명은 RFC 5987 filename*로만 안전하게 실린다.
        quoted_name = quote(material.filename)
        response = HttpResponse(bytes(material.original_pdf), content_type="application/pdf")
        response["Content-Disposition"] = (
            f"inline; filename*=UTF-8''{quoted_name}"
        )
        return response


class ClassConversationsView(APIView):
    """내가 이 수업에서 이어간 대화들과, 끝난 회차의 요약.

    요약은 별도 스케줄러 없이 **조회할 때** 만든다. 수업이 끝난 뒤 들어오면
    그때 만들어져 보이는 것으로 충분하고, 이 규모에서 크론을 들일 이유가 없다.
    한 번에 하나만 만든다 — 밀린 대화가 여럿이면 응답이 그만큼 느려진다.
    """

    def get(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        conversations = Conversation.objects.filter(
            owner=request.user, class_offering=offering)

        week = request.query_params.get("week")
        if week:
            try:
                conversations = conversations.filter(week=int(week))
            except ValueError:
                return Response({"detail": "week는 정수여야 합니다."},
                                status=status.HTTP_400_BAD_REQUEST)

        conversations = list(conversations)
        self._summarize_one_if_due(conversations)
        return Response(ConversationSerializer(
            conversations, many=True,
            context={"materials": _my_materials(request.user, offering)},
        ).data)

    @staticmethod
    def _summarize_one_if_due(conversations):
        for conversation in conversations:
            if conversation.summarized_at or not conversation.is_over():
                continue
            result = summarize(conversation)
            if result:
                conversation.apply_summary(result)
            return  # 요청 하나에 요약 하나. 밀린 것은 다음 조회에서 이어 만든다.


class QuestionDetailView(APIView):
    def get(self, request, question_id):
        question = get_object_or_404(
            Question.objects.select_related("author", "answer", "class_offering"),
            id=question_id,
        )
        # 상세는 related-questions가 노출하는 ID도 열 수 있어야 하므로 계보 게이트를 쓴다.
        require_lineage_enrollment(request.user, question.class_offering_id)
        return Response(QuestionSerializer(question).data)


class RelatedQuestionsView(APIView):
    """같은 계보의 지난 학기 질문. 읽기 전용, week로 거를 수 있다."""

    def get(self, request, class_id):
        offering = require_lineage_enrollment(request.user, class_id)
        # 사소하거나 중복이라 내려진 질문은 후배에게 보이지 않는다.
        questions = (Question.objects
                     .filter(class_offering=offering, archived=True)
                     .select_related("author", "answer"))

        week = request.query_params.get("week")
        if week:
            try:
                week_number = int(week)
            except ValueError:
                return Response({"detail": "week는 1~16 사이 정수여야 합니다."},
                                status=status.HTTP_400_BAD_REQUEST)
            if not MIN_WEEK <= week_number <= MAX_WEEK:
                return Response({"detail": "week는 1~16 사이 정수여야 합니다."},
                                status=status.HTTP_400_BAD_REQUEST)
            questions = questions.filter(week=week_number)

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(questions, request)
        return paginator.get_paginated_response(
            ArchivedQuestionSerializer(page, many=True).data
        )
