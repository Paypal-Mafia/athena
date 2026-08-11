from rest_framework import serializers

from .models import MAX_WEEK, MIN_WEEK, Question
from .services.material import locate_evidence

# Postgres 행에 그대로 담기는 만큼 무한정 커지면 안 된다 — 20MB로 막는다.
MAX_UPLOAD_SIZE = 20 * 1024 * 1024


class QuestionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    answer = serializers.SerializerMethodField()
    evidence = serializers.SerializerMethodField()
    source = serializers.SerializerMethodField()
    sources = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = ["id", "week", "content", "author_name", "created_at", "answer",
                  "evidence", "source", "sources"]

    def get_answer(self, obj):
        """답변이 없으면 null. 프론트는 이때 "답변 준비 중"을 보여준다."""
        answer = getattr(obj, "answer", None)
        return answer.content if answer else None

    def get_source(self, obj):
        """"material" | "web" | null. 화면이 이 값으로 근거를 다르게 그린다.

        답변이 없으면 null이다 — 없는 답변에 출처를 붙이면 화면이 그것을 그린다.
        """
        answer = getattr(obj, "answer", None)
        return answer.source if answer else None

    def get_sources(self, obj):
        """인터넷 검색으로 답했을 때의 출처. 자료 기반 답변은 빈 목록이다."""
        answer = getattr(obj, "answer", None)
        return (answer.web_sources or []) if answer else []

    def get_evidence(self, obj):
        """근거 주차·페이지·인용문과, 읽는 사람의 자료에서 칠할 구간.

        spans는 **읽는 사람 본인의 자료**에서 계산한다. 자료를 안 올렸거나 남의
        질문을 보는 경우 빈 목록이 되고, 화면은 페이지 이동까지만 한다.
        """
        answer = getattr(obj, "answer", None)
        if not answer or not answer.evidence_page:
            return None

        # 근거가 다른 주차에 있을 수 있다(크로스위크). 그때 질문의 주차에서
        # 구간을 찾으면 엉뚱한 페이지의 글자를 칠한다.
        week = answer.evidence_week or obj.week
        material = (self.context.get("materials") or {}).get(week)
        spans = []
        if material:
            spans = locate_evidence(
                material.page_text(answer.evidence_page), answer.evidence_quote
            )
        return {
            "week": week,
            "page": answer.evidence_page,
            "quote": answer.evidence_quote,
            "spans": [list(span) for span in spans],
        }


class AnchorAtSerializer(serializers.Serializer):
    """메모 카드가 놓인 자리. 슬라이드 **밖**이 정상이다 — 카드는 옆에 뜬다."""

    u = serializers.FloatField(min_value=-10, max_value=10)
    v = serializers.FloatField(min_value=-10, max_value=10)


class AnchorSerializer(serializers.Serializer):
    """학생이 가리킨 자리.

    text는 프롬프트에 그대로 실린다. 길이 상한이 곧 프롬프트 예산이므로
    프론트의 MAX_ANCHOR(src/pages/anchorText.js)와 **같은 값이어야 한다** —
    어긋나면 학생이 정상적으로 찍은 자리가 400으로 튕긴다.
    """

    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    page = serializers.IntegerField(min_value=1)
    # 핀은 슬라이드 위에 꽂힌다. 0~1 밖이면 화면이 만들어낸 좌표가 아니다.
    u = serializers.FloatField(min_value=0, max_value=1)
    v = serializers.FloatField(min_value=0, max_value=1)
    text = serializers.CharField(max_length=400, allow_blank=True, trim_whitespace=False)
    at = AnchorAtSerializer(required=False)


class ArchivedQuestionSerializer(QuestionSerializer):
    """지난 학기 아카이브용 — 재작성된 질문을 보여준다.

    대화 중 나온 "그럼 왜 O(n)이야?"를 그대로 내려주면 맥락 없이 보는 후배에게
    아무 뜻도 주지 못한다.
    """

    content = serializers.CharField(source="archive_text", read_only=True)


class QuestionCreateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=2000)
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    # 캔버스에서 온 질문만 앵커가 있다. 기존 화면은 안 보낸다.
    anchor = AnchorSerializer(required=False)


class ConversationSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    week = serializers.IntegerField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True)
    ends_at = serializers.DateTimeField(read_only=True)
    summary = serializers.CharField(read_only=True)
    is_over = serializers.SerializerMethodField()
    questions = serializers.SerializerMethodField()

    def get_is_over(self, obj):
        return obj.is_over()

    def get_questions(self, obj):
        """이 대화의 문답을 시간순으로. 새로고침해도 대화가 보여야 한다."""
        turns = obj.questions.select_related("author", "answer").order_by("created_at", "id")
        return QuestionSerializer(turns, many=True, context=self.context).data


class MaterialUploadSerializer(serializers.Serializer):
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    file = serializers.FileField()

    def validate_file(self, value):
        if value.size > MAX_UPLOAD_SIZE:
            raise serializers.ValidationError(
                "파일 크기는 20MB를 넘을 수 없습니다."
            )
        return value


class MaterialSummarySerializer(serializers.Serializer):
    """자료 목록용 — 본문 없이 어느 주차에 몇 페이지가 있는지만."""

    week = serializers.IntegerField(read_only=True)
    filename = serializers.CharField(read_only=True)
    page_count = serializers.IntegerField(read_only=True)


class MaterialDetailSerializer(MaterialSummarySerializer):
    """뷰어용 — 페이지별 텍스트까지. 올린 본인에게만 내려간다.

    has_file/file_url은 원본 PDF가 있는지, 있으면 어디서 받는지를 알려준다.
    프론트는 has_file이 참이면 PDF 뷰어를, 아니면 기존 텍스트 뷰어를 쓴다.
    원본 바이트 자체는 여기 담지 않는다 — 별도 파일 엔드포인트로만 내려간다.
    """

    pages = serializers.JSONField(read_only=True)
    has_file = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()

    def get_has_file(self, obj):
        return obj.original_pdf is not None

    def get_file_url(self, obj):
        if obj.original_pdf is None:
            return None
        return f"/api/classes/{obj.class_offering_id}/materials/{obj.week}/file"
