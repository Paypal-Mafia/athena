from rest_framework import serializers

from .models import MAX_WEEK, MIN_WEEK, Question
from .services.material import locate_evidence


class QuestionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    answer = serializers.SerializerMethodField()
    evidence = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = ["id", "week", "content", "author_name", "created_at", "answer", "evidence"]

    def get_answer(self, obj):
        """답변이 없으면 null. 프론트는 이때 "답변 준비 중"을 보여준다."""
        answer = getattr(obj, "answer", None)
        return answer.content if answer else None

    def get_evidence(self, obj):
        """근거 페이지·인용문과, 읽는 사람의 자료에서 칠할 구간.

        spans는 **읽는 사람 본인의 자료**에서 계산한다. 자료를 안 올렸거나 남의
        질문을 보는 경우 빈 목록이 되고, 화면은 페이지 이동까지만 한다.
        """
        answer = getattr(obj, "answer", None)
        if not answer or not answer.evidence_page:
            return None

        material = (self.context.get("materials") or {}).get(obj.week)
        spans = []
        if material:
            spans = locate_evidence(
                material.page_text(answer.evidence_page), answer.evidence_quote
            )
        return {
            "page": answer.evidence_page,
            "quote": answer.evidence_quote,
            "spans": [list(span) for span in spans],
        }


class QuestionCreateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=2000)
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)


class MaterialUploadSerializer(serializers.Serializer):
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
    file = serializers.FileField()


class MaterialSummarySerializer(serializers.Serializer):
    """자료 목록용 — 본문 없이 어느 주차에 몇 페이지가 있는지만."""

    week = serializers.IntegerField(read_only=True)
    filename = serializers.CharField(read_only=True)
    page_count = serializers.IntegerField(read_only=True)


class MaterialDetailSerializer(MaterialSummarySerializer):
    """뷰어용 — 페이지별 텍스트까지. 올린 본인에게만 내려간다."""

    pages = serializers.JSONField(read_only=True)
