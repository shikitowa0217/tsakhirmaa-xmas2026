from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import otp
from .serializers import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
    tokens_for,
)


def client_ip(request) -> str | None:
    # nginx X-Real-IP-г жинхэнэ клиентийн IP-гаар дарж тавьдаг (deploy/nginx). X-Forwarded-For-ийг клиент хуурч болно.
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR") or None


class ClientIpThrottle(ScopedRateThrottle):
    def get_ident(self, request):
        return client_ip(request) or ""


class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"user": UserSerializer(user).data, **tokens_for(user)}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response({"user": UserSerializer(user).data, **tokens_for(user)})


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class PasswordResetRequestView(APIView):
    """Имэйл эсвэл утас руу 6 оронтой код илгээнэ. Бүртгэл байгаа эсэхээс үл хамааран ижил хариу өгнө."""

    throttle_classes = [ClientIpThrottle]
    throttle_scope = "otp_request"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data["identifier"]
        otp.request_code(identifier, ip=client_ip(request))
        return Response({
            "channel": otp.channel_for(identifier),
            "expires_in": settings.PASSWORD_RESET_OTP_TTL_MINUTES * 60,
            "resend_in": int(otp.RESEND_COOLDOWN.total_seconds()),
        })


class PasswordResetConfirmView(APIView):
    """Код зөв бол шинэ нууц үгийг тавьж, шууд нэвтрүүлнэ. Хуучин бүх token хүчингүй болно."""

    throttle_classes = [ClientIpThrottle]
    throttle_scope = "otp_confirm"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = otp.find_user(data["identifier"])
        try:
            # Буруу нууц үгэнд кодын оролдлого зарцуулахгүй.
            validate_password(data["password"], user)
        except DjangoValidationError as e:
            return Response({"password": list(e.messages)}, status=status.HTTP_400_BAD_REQUEST)
        user = otp.verify_and_reset(data["identifier"], data["code"], data["password"])
        if user is None:
            return Response(
                {"code": ["Код буруу эсвэл хугацаа нь дууссан байна. Шинэ код авна уу."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"user": UserSerializer(user).data, **tokens_for(user)})
