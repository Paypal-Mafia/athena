from rest_framework import serializers

from .models import MAX_WEEK, MIN_WEEK, Question
from .services.material import find_quote, locate_evidence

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
        # anchor는 캔버스에서 온 질문에만 있고 나머지는 null이다. 복습 화면이
        # 이 값으로 핀을 그릴지 말지를 가른다 — null인 것에 핀을 찍으면 없는
        # 정밀도를 꾸며내는 것이고, 학생은 그 점을 근거로 읽는다.
        fields = ["id", "week", "content", "author_name", "created_at", "answer",
                  "evidence", "source", "sources", "anchor"]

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

    def get_evidence(self, obj):
        """선배 질문의 근거를 **내 자료 위에서 다시 찾는다.**

        부모는 답변에 적힌 쪽 번호를 그대로 믿는다. 같은 자료를 보는 내
        질문에는 맞지만 선배 질문에는 틀리다 — 계보는 학수번호+학과로 잇고
        (permissions.require_lineage_enrollment) 선배와 나는 다른 개설강좌,
        곧 다른 PDF다. 교수가 슬라이드 한 장만 끼워 넣어도 12쪽이 서로 다른
        내용이 된다. 번호를 믿으면 엉뚱한 슬라이드에 붙는데 화면상 멀쩡해
        보여서 아무도 못 짚는다.

        그래서 여기서는 번호가 아니라 인용문 글자로 자리를 찾고, `page`는
        **읽는 사람의 쪽 번호**가 된다 — 화면이 그리는 자료가 그것이다.

        못 찾으면 None이다. 쪽 번호로 물러나지 않는다. 그것이 위에 적은 그
        실패로 정확히 되돌아가는 길이다 — 화면은 이 None을 보고 아무 표식도
        그리지 않는다.
        """
        answer = getattr(obj, "answer", None)
        if not answer or not answer.evidence_quote:
            return None

        week = answer.evidence_week or obj.week
        material = (self.context.get("materials") or {}).get(week)
        if not material:
            return None

        found = find_quote(material.page_map(), answer.evidence_quote)
        if not found:
            return None

        page, spans = found
        return {
            "week": week,
            "page": page,
            "quote": answer.evidence_quote,
            "spans": [list(span) for span in spans],
        }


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


class WeekReportSerializer(serializers.Serializer):
    """교수님이 읽는 한 주차 — 개념, 막힌 인원, 질문 원문, 요약문 한 문단.

    **질문은 문자열로만 내려간다.** id도 작성자도 담지 않는다. 필드를 비워 두는
    것과 자리를 안 만드는 것은 다르다 — 자리가 있으면 언젠가 화면이 그것을 그리고,
    이름이 보인다는 걸 알면 학생은 솔직하게 못 묻는다. 그러면 이 리포트의 재료
    자체가 마른다. 교수가 개별 학생을 짚고 들어갈 경로도 여기서 함께 닫힌다.
    """

    week = serializers.IntegerField(read_only=True)
    summary = serializers.CharField(read_only=True)
    built_at = serializers.DateTimeField(read_only=True)
    question_count = serializers.SerializerMethodField()
    concepts = serializers.SerializerMethodField()
    untagged = serializers.SerializerMethodField()

    def get_concepts(self, obj):
        return [{
            "name": row["name"],
            "student_count": row["student_count"],
            "question_count": row["question_count"],
            "questions": [question.archive_text for question in row["questions"]],
        } for row in obj.concept_rows()]

    def get_untagged(self, obj):
        return [question.archive_text for question in obj.untagged_questions()]

    def get_question_count(self, obj):
        """화면에 실제로 보이는 질문 수.

        저장된 id 중 사라진 것은 위 두 목록에서 이미 빠졌다. 여기서 DB를 따로
        세면 화면의 합과 이 숫자가 어긋나고, 교수는 그 차이를 설명받을 길이 없다.
        """
        tagged = sum(row["question_count"] for row in obj.concept_rows())
        return tagged + len(obj.untagged_questions())


class WeekReportSummarySerializer(serializers.Serializer):
    """주차 목록용 — 어느 주차에 질문이 몇 건 있고, 리포트가 이미 구워졌는지.

    `has_report`가 거짓인 주차는 열었을 때 그 자리에서 만들어진다. 화면이 그
    둘을 다르게 그릴 수 있어야 교수가 몇 초를 기다릴 이유를 안다.
    """

    week = serializers.IntegerField(read_only=True)
    question_count = serializers.IntegerField(read_only=True)
    has_report = serializers.BooleanField(read_only=True)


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
