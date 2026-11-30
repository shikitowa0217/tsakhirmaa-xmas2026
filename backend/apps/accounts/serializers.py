from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .validators import normalize_phone, validate_phone

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "phone", "full_name", "is_staff", "is_contest_manager", "is_gate_staff"]
        # Имэйлийг OTP-оор баталгаажуулдаг, утас давхцахгүй байх ёстой тул энд солихгүй.
        read_only_fields = ["id", "email", "phone", "is_staff", "is_contest_manager", "is_gate_staff"]


class RegisterSerializer(serializers.ModelSerializer):
    """Бүртгэлийн мэдээллийг шалгана. Хэрэглэгч OTP баталгаажсаны дараа registration.verify-д үүснэ."""

    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
    # +976, зай, зураастай оруулж болно — validate_phone хэвийн болгоод 8 оронтой эсэхийг шалгана.
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = User
        fields = ["email", "phone", "full_name", "password"]

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Энэ имэйлээр бүртгэл үүссэн байна.")
        return value

    def validate_phone(self, value):
        validate_phone(value)
        value = normalize_phone(value)
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("Энэ дугаараар бүртгэл үүссэн байна.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(email=attrs["email"], phone=attrs["phone"]))
        return attrs


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(help_text="Имэйл эсвэл утасны дугаар")
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(self.context.get("request"), username=attrs["identifier"], password=attrs["password"])
        if user is None:
            raise serializers.ValidationError("Нэвтрэх нэр эсвэл нууц үг буруу байна.")
        attrs["user"] = user
        return attrs


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class PasswordResetRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=254, help_text="Имэйл эсвэл утасны дугаар")

    def validate_identifier(self, value):
        value = value.strip()
        if "@" not in value:
            validate_phone(value)
        return value


class PasswordResetConfirmSerializer(PasswordResetRequestSerializer):
    code = serializers.CharField(max_length=12)
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)
