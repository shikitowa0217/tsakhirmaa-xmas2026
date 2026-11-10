from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model

from .validators import normalize_phone


class EmailOrPhoneBackend(ModelBackend):
    """`username` талбарт имэйл эсвэл утасны дугаар өгч нэвтэрнэ."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get("email") or "").strip()
        if not identifier or password is None:
            return None
        User = get_user_model()
        if "@" in identifier:
            lookup = {"email__iexact": identifier}
        else:
            lookup = {"phone": normalize_phone(identifier)}
        user = User.objects.filter(**lookup).first()
        if user is None:
            User().set_password(password)  # timing attack-аас сэргийлэх
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
