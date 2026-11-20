from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import lockout, otp, registration
from .serializers import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserSerializer,
    tokens_for,
)


def client_ip(request) -> str | None:
    # RealIpMiddleware nginx-ийн X-Real-IP-г REMOTE_ADDR болгосон байна (X-Forwarded-For-т итгэхгүй).
    return request.META.get("REMOTE_ADDR") or None


class OtpThrottleMixin:
    throttle_classes = [ScopedRateThrottle]


def _otp_timing():
    return {"expires_in": settings.OTP_TTL_MINUTES * 60, "resend_in": int(otp.RESEND_COOLDOWN.total_seconds())}


class RegisterStartView(OtpThrottleMixin, APIView):
    """Бүртгэлийн 1-р алхам: имэйл рүү нэг, утас руу нэг 6 оронтой код илгээнэ."""

    throttle_scope = "otp_request"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pending = registration.start(**serializer.validated_data, ip=client_ip(request))
        return Response({"token": pending.token, "email": pending.email, "phone": pending.phone, **_otp_timing()})


class RegisterResendView(OtpThrottleMixin, APIView):
    throttle_scope = "otp_request"

    def post(self, request):
        registration.resend(request.data.get("token"), request.data.get("channel"), ip=client_ip(request))
        return Response(_otp_timing())


class RegisterVerifyView(OtpThrottleMixin, APIView):
    """Бүртгэлийн 2-р алхам: хоёр код зөв бол бүртгэл үүсч, шууд нэвтэрнэ."""

    throttle_scope = "otp_confirm"

    def post(self, request):
        user = registration.verify(
            request.data.get("token"), request.data.get("email_code"), request.data.get("phone_code"),
        )
        return Response({"user": UserSerializer(user).data, **tokens_for(user)}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    def post(self, request):
        identifier = str(request.data.get("identifier") or "")
        ip = client_ip(request) or ""
        until = lockout.locked_until(identifier, ip)
        if until:
            minutes = max(1, -(-int((until - timezone.now()).total_seconds()) // 60))
            return Response(
                {
                    "detail": f"Олон удаа буруу оролдсон тул энэ бүртгэлээр нэвтрэх {minutes} минут түр хаагдлаа. "
                    "Нууц үгээ мартсан бол «Нууц үгээ мартсан уу?»-г ашиглана уу.",
                    "locked": True,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        serializer = LoginSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            if "non_field_errors" in serializer.errors:  # нэр/нууц үг буруу (хоосон талбар биш)
                lockout.record_failure(identifier, ip)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.validated_data["user"]
        lockout.clear_failures(user=user, ip=ip)
        return Response({"user": UserSerializer(user).data, **tokens_for(user)})


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class PasswordResetRequestView(APIView):
    """Имэйл эсвэл утас руу 6 оронтой код илгээнэ. Бүртгэл байгаа эсэхээс үл хамааран ижил хариу өгнө."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_request"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data["identifier"]
        otp.request_code(identifier, ip=client_ip(request))
        return Response({"channel": otp.channel_for(identifier), **_otp_timing()})


class PasswordResetConfirmView(APIView):
    """Код зөв бол шинэ нууц үгийг тавьж, шууд нэвтрүүлнэ. Хуучин бүх token хүчингүй болно."""

    throttle_classes = [ScopedRateThrottle]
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
