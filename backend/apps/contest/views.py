import os
from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.http import content_disposition_header
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.events.services import current_event

from .models import (
    AUDIO_EXTENSIONS, MAX_AUDIO_BYTES, MAX_SCRIPT_BYTES, MAX_VIDEO_BYTES, SCRIPT_EXTENSIONS, VIDEO_EXTENSIONS,
    Contest, ContestRegistration,
    MaterialsStatus,
)
from .desk import can_manage_contests
from .serializers import FORM_SERIALIZERS, ContestSerializer, shared_registration_data


def _contest(slug) -> Contest:
    return get_object_or_404(Contest, event=current_event(), slug=slug, is_published=True)


def _registrations():
    return ContestRegistration.objects.select_related("contest").prefetch_related(
        "members", "payments"
    )


class ContestListView(generics.ListAPIView):
    serializer_class = ContestSerializer
    pagination_class = None

    def get_queryset(self):
        return Contest.objects.filter(event=current_event(), is_published=True)


class ContestRegistrationCreateView(generics.CreateAPIView):
    """Тэмцээний маягтын төрлөөс хамаарч зохих serializer-ээр бүртгэнэ. Зөвхөн нэвтэрсэн хэрэглэгч."""

    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.contest = _contest(kwargs["slug"])

    def get_serializer_class(self):
        return FORM_SERIALIZERS[self.contest.form_type]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "contest": self.contest}


class MyContestRegistrationsView(APIView):
    """Хэрэглэгч өөрийн бүртгэл, төлбөрийн үлдэгдэл, ая/зохиолын төлөвийг хянана."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        regs = _registrations().filter(user=request.user)
        return Response([FORM_SERIALIZERS[r.contest.form_type](r).data for r in regs])


class SharedRegistrationView(APIView):
    """Багийн ахлагчийн хуваалцсан холбоосоор бүртгэл, төлбөрийн мэдээллийг нэвтрэхгүйгээр харна."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token):
        reg = get_object_or_404(_registrations(), share_token=token, contest__is_published=True)
        return Response(shared_registration_data(reg))


def _check_file(f, extensions, max_bytes, label):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in extensions:
        raise ValidationError({label: f"Зөвшөөрөгдөх төрөл: {', '.join(extensions)}"})
    if f.size > max_bytes:
        raise ValidationError({label: f"Файлын хэмжээ {max_bytes // (1024 * 1024)}MB-аас ихгүй байх ёстой."})


class MaterialsUploadView(APIView):
    """Үзүүлбэрийн ая (audio), зохиол (script) байршуулах. Эцсийн хугацаанаас өмнө, өөрийн бүртгэлд."""

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser]

    @transaction.atomic
    def post(self, request, pk):
        reg = get_object_or_404(_registrations().select_for_update(of=("self",)), pk=pk, user=request.user)
        if reg.status == "cancelled":
            raise ValidationError("Цуцлагдсан бүртгэл байна.")
        deadline = reg.contest.materials_deadline
        if deadline and timezone.now() > deadline:
            raise ValidationError("Ая, зохиол байршуулах хугацаа дууссан.")
        audio, script = request.FILES.get("audio"), request.FILES.get("script")
        if not audio and not script:
            raise ValidationError("Ая/бичлэг эсвэл зохиолын файл сонгоно уу.")
        if audio:
            # Ая (аудио) эсвэл үзүүлбэрийн бичлэг (видео) — төрлөөс хамаарч хэмжээний хязгаар өөр.
            is_video = os.path.splitext(audio.name)[1].lower() in VIDEO_EXTENSIONS
            _check_file(
                audio,
                AUDIO_EXTENSIONS + VIDEO_EXTENSIONS,
                MAX_VIDEO_BYTES if is_video else MAX_AUDIO_BYTES,
                "audio",
            )
        if script:
            _check_file(script, SCRIPT_EXTENSIONS, MAX_SCRIPT_BYTES, "script")
        for field, f in (("audio_file", audio), ("script_file", script)):
            if f:
                old = getattr(reg, field)
                if old:
                    old.delete(save=False)
                getattr(reg, field).save(f"{field.split('_')[0]}{os.path.splitext(f.name)[1].lower()}", f, save=False)
        # Шинэ файл орвол админ дахин хянана.
        reg.materials_status = MaterialsStatus.SUBMITTED
        reg.materials_note = ""
        reg.materials_submitted_at = timezone.now()
        reg.save()
        return Response(FORM_SERIALIZERS[reg.contest.form_type](reg).data)


MATERIALS_LINK_SALT = "contest-materials-link"
MATERIALS_LINK_MAX_AGE = 5 * 60  # секунд — холбоосыг дармагц татаж эхэлдэг тул богино хангалттай


def _material(reg: ContestRegistration, kind: str):
    f = {"audio": reg.audio_file, "script": reg.script_file}.get(kind)
    if not f:
        raise ValidationError("Файл байхгүй.")
    return f


def _serve_material(reg: ContestRegistration, kind: str, f):
    """Файлыг хадгалах цонхтой татуулна.

    Production-д (MEDIA_X_ACCEL) nginx файлыг дискнээс шууд дамжуулна: gunicorn worker эзлэгдэхгүй,
    Range дэмжинэ (тасарсан татах үргэлжилнэ). Local/test-д Django өөрөө stream хийнэ.
    """
    name = f"{reg.team_name}-{kind}{os.path.splitext(f.name)[1]}"
    if not settings.MEDIA_X_ACCEL:
        return FileResponse(f.open("rb"), as_attachment=True, filename=name)
    response = HttpResponse()
    # Content-Type-г nginx файлын өргөтгөлөөр тавина.
    del response["Content-Type"]
    response["Content-Disposition"] = content_disposition_header(True, name)
    response["X-Accel-Redirect"] = f"/{settings.URL_PREFIX}protected-media/{quote(f.name)}"
    return response


class MaterialsDownloadView(APIView):
    """Ая/бичлэг, зохиол татах — бүртгэл эзэмшигч, админ эсвэл тэмцээн хариуцагч."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, kind):
        reg = get_object_or_404(ContestRegistration, pk=pk)
        if reg.user_id != request.user.id and not can_manage_contests(request.user):
            raise PermissionDenied()
        return _serve_material(reg, kind, _material(reg, kind))


class MaterialsLinkView(APIView):
    """Энгийн холбоосоор татах богино хугацаатай token олгоно.

    API нь Bearer token шаарддаг тул `<a href>` шууд ажиллахгүй. Энэ token-той холбоосыг browser
    ердийн татах байдлаар нээнэ: progress харагдана, файл санах ойд бүхэлдээ ачаалагдахгүй.
    """

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, kind):
        reg = get_object_or_404(ContestRegistration, pk=pk)
        if reg.user_id != request.user.id and not can_manage_contests(request.user):
            raise PermissionDenied()
        f = _material(reg, kind)
        # Файлын нэрийг оруулснаар файл солигдвол хуучин холбоос хүчингүй болно.
        token = signing.dumps({"r": reg.pk, "k": kind, "f": f.name}, salt=MATERIALS_LINK_SALT, compress=True)
        return Response({"token": token, "expires_in": MATERIALS_LINK_MAX_AGE})


class MaterialsLinkDownloadView(APIView):
    """MaterialsLinkView-ийн олгосон token-оор файл татна (нэвтрэлт шаардахгүй, token хугацаатай)."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request, token):
        try:
            data = signing.loads(token, salt=MATERIALS_LINK_SALT, max_age=MATERIALS_LINK_MAX_AGE)
        except signing.BadSignature:
            raise Http404()  # хугацаа дууссан (SignatureExpired) ч мөн адил
        reg = get_object_or_404(ContestRegistration, pk=data.get("r"))
        kind = data.get("k")
        f = {"audio": reg.audio_file, "script": reg.script_file}.get(kind)
        if not f or f.name != data.get("f"):
            raise Http404()
        return _serve_material(reg, kind, f)
