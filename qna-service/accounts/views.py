from django.contrib.auth import login, logout
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, SignupSerializer


def _account_payload(user):
    # major/sejong_verified는 화면이 "이 계정은 학교가 확인해 준 계정"임을 보여주기 위한
    # 것이다. 확인 시각 자체는 내보내지 않는다 - 화면이 쓸 일이 없고, 계정 하나하나의
    # 가입 시점은 굳이 브라우저까지 나갈 이유가 없다.
    return {
        "student_id": user.username,
        "name": user.name,
        "major": user.major,
        "sejong_verified": user.is_sejong_verified,
    }


class SignupView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(_account_payload(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        return Response(_account_payload(user))


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """새로고침 후 프론트가 세션 유무를 확인하는 용도. 미로그인이면 DRF 기본 403."""

    def get(self, request):
        return Response(_account_payload(request.user))
