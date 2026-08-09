from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import MAX_WEEK, MIN_WEEK, Answer, Question
from .permissions import require_enrollment, require_lineage_enrollment
from .serializers import QuestionCreateSerializer, QuestionSerializer
from .services.answer import generate_answer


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
            QuestionSerializer(page, many=True).data
        )

    def post(self, request, class_id):
        offering = require_enrollment(request.user, class_id)
        form = QuestionCreateSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        question = Question.objects.create(
            class_offering=offering,
            author=request.user,
            week=form.validated_data["week"],
            content=form.validated_data["content"],
        )

        # 답변 생성이 실패해도 질문은 이미 저장됐다. Answer만 안 생긴다.
        text = generate_answer(offering, question.content, question.week)
        if text:
            Answer.objects.create(question=question, content=text)

        question.refresh_from_db()
        return Response(QuestionSerializer(question).data,
                        status=status.HTTP_201_CREATED)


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
        questions = (Question.objects
                     .filter(class_offering=offering)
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
            QuestionSerializer(page, many=True).data
        )
