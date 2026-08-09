from django.contrib.auth import authenticate, get_user_model
from rest_framework import serializers

User = get_user_model()


class SignupSerializer(serializers.Serializer):
    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=4)
    name = serializers.CharField(max_length=30)

    def validate_student_id(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("이미 가입된 학번입니다.")
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["student_id"],
            password=validated_data["password"],
            name=validated_data["name"],
        )


class LoginSerializer(serializers.Serializer):
    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs["student_id"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("학번 또는 비밀번호가 올바르지 않습니다.")
        attrs["user"] = user
        return attrs
