import logging

from django.contrib.auth import authenticate, get_user_model
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import APIException

from accounts.services import sejong_member

User = get_user_model()
logger = logging.getLogger(__name__)


class SejongAuthUnavailable(APIException):
    """확인 불가는 거부가 아니다.

    세종대 사이트가 답을 못 준 것을 400("비밀번호가 틀렸습니다")으로 돌려주면, 학교
    서버가 흔들리는 동안 멀쩡한 학생이 자기 비밀번호를 의심하며 몇 번이고 다시 친다.
    503은 "네 잘못이 아니고 잠시 후 다시"라는 뜻이고, 그게 사실이다.
    """

    status_code = 503
    default_detail = "세종대 확인 서버에 지금 연결할 수 없어요. 잠시 후 다시 시도해 주세요."
    default_code = "sejong_auth_unavailable"


class SignupSerializer(serializers.Serializer):
    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True, min_length=4)
    name = serializers.CharField(max_length=30)
    # 세종대 포털 비밀번호. 확인에 한 번 쓰고 버린다 — 어떤 필드로도 저장되지 않는다.
    # write_only만으로는 부족해서 accounts/tests/test_signup_sejong.py가 실제로
    # 저장된 행을 뒤져 이 문자열이 없다는 걸 확인한다.
    sejong_password = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )

    def validate_student_id(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("이미 가입된 학번입니다.")
        return value

    def validate(self, attrs):
        if not sejong_member.is_required():
            return attrs

        portal_password = attrs.get("sejong_password") or ""
        if not portal_password:
            raise serializers.ValidationError({
                "sejong_password": "세종대 포털 비밀번호를 입력해 주세요. 재학생 확인에만 쓰고 저장하지 않아요.",
            })

        verdict = sejong_member.verify(attrs["student_id"], portal_password)
        if verdict.verified is None:
            logger.warning("세종대 확인 불가: reason=%s", verdict.reason)
            raise SejongAuthUnavailable()
        if verdict.verified is False:
            raise serializers.ValidationError({
                "sejong_password": "세종대 학번 또는 포털 비밀번호가 올바르지 않습니다.",
            })

        attrs["verdict"] = verdict
        return attrs

    def create(self, validated_data):
        verdict = validated_data.get("verdict")
        return User.objects.create_user(
            username=validated_data["student_id"],
            password=validated_data["password"],
            # 학교가 확인해 준 이름이 있으면 그게 이긴다. 사람이 적은 이름은 아무 근거가
            # 없고, 학교 기록은 근거다. PortalSSOToken처럼 이름을 안 주는 방식으로
            # 확인되면 적어 낸 이름이 그대로 남는다.
            name=(verdict.name if verdict and verdict.name else validated_data["name"]),
            major=(verdict.major if verdict else ""),
            sejong_verified_at=(timezone.now() if verdict else None),
            sejong_verified_by=(verdict.authenticator if verdict else ""),
        )


class LoginSerializer(serializers.Serializer):
    """로그인은 세종대를 부르지 않는다.

    확인은 가입 때 한 번이면 족하고, 매번 부르면 (1) 포털 비밀번호가 우리 쪽을 지나가는
    횟수가 로그인 횟수만큼 늘어나며 (2) 학교 사이트가 죽는 순간 우리 서비스도 같이 죽는다.
    """

    student_id = serializers.CharField(max_length=20)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(username=attrs["student_id"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("학번 또는 비밀번호가 올바르지 않습니다.")
        attrs["user"] = user
        return attrs
