from rest_framework import serializers

from .models import ClassOffering


class ClassOfferingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClassOffering
        fields = ["id", "year", "semester", "course_code", "section", "dept",
                  "name", "professor", "schedule", "room"]
