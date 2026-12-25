from django.conf import settings
from django.db import models


class McpConnection(models.Model):
    """Админы зөвшөөрсөн нэг Claude холболт. Устгамагц тэр даруй хандах эрхгүй болно.

    Код, token-ийг өөрийг нь биш, зөвхөн SHA-256 hash-ийг хадгална.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mcp_connections",
                             verbose_name="Хэрэглэгч")
    redirect_uri = models.CharField("Буцах хаяг", max_length=300)
    # Нууц үг солигдвол таарахаа больж, холболт хүчингүй болно.
    session_hash = models.CharField(max_length=128, editable=False)
    code_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    code_challenge = models.CharField(max_length=128, editable=False)
    access_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    access_expires_at = models.DateTimeField(null=True, editable=False)
    refresh_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    # Код ашиглагдаагүй үед кодын, дараа нь refresh token-ийн дуусах хугацаа.
    expires_at = models.DateTimeField("Дуусах хугацаа")
    created_at = models.DateTimeField("Холбосон", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Claude холболт"
        verbose_name_plural = "Claude холболтууд"

    def __str__(self):
        return f"{self.user} {self.created_at:%Y-%m-%d %H:%M}"


class McpAction(models.Model):
    """Claude-аар хийсэн өөрчлөлт бүрийн тэмдэглэл (уншсан үйлдлийг тэмдэглэхгүй)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name="Хэрэглэгч")
    tool = models.CharField("Үйлдэл", max_length=64)
    arguments = models.JSONField("Утгууд")
    # Хоосон бол үйлдэл дундаа алдаагаар тасарсан.
    status_code = models.PositiveSmallIntegerField("Үр дүн (HTTP)", null=True)
    created_at = models.DateTimeField("Огноо", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Claude-ийн үйлдэл"
        verbose_name_plural = "Claude-ийн үйлдлүүд"

    def __str__(self):
        return f"{self.tool} {self.created_at:%Y-%m-%d %H:%M}"
