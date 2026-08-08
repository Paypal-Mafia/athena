from rest_framework import serializers

from .models import MAX_WEEK, MIN_WEEK, Question


class QuestionSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    answer = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = ["id", "week", "content", "author_name", "created_at", "answer"]

    def get_answer(self, obj):
        """답변이 없으면 null. 프론트는 이때 "답변 준비 중"을 보여준다."""
        answer = getattr(obj, "answer", None)
        return answer.content if answer else None


class QuestionCreateSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=2000)
    week = serializers.IntegerField(min_value=MIN_WEEK, max_value=MAX_WEEK)
