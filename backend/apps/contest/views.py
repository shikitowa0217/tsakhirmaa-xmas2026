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

from .materials import check_upload
from .models import Contest, ContestRegistration, MaterialsStatus, RegistrationFile
from .desk import can_manage_contests
from .serializers import FORM_SERIALIZERS, ContestSerializer, shared_registration_data


def _contest(slug) -> Contest:
    return get_object_or_404(Contest.objects.main_site(), event=current_event(), slug=slug, is_published=True)


def _registrations():
    return ContestRegistration.objects.select_related("contest").prefetch_related(
        "members", "payments", "refunds", "files"
    )


class ContestListView(generics.ListAPIView):
    serializer_class = ContestSerializer
    pagination_class = None

    def get_queryset(self):
        return Contest.objects.main_site().filter(event=current_event(), is_published=True)


class ContestRegistrationCreateView(generics.CreateAPIView):
    """Тэмцээний маягтын төрлөөс хамаарч зохих serializer-ээр бүртгэнэ. Зөвхөн нэвтэрсэн хэрэглэгч."""

    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.contest = _contest(kwargs["slug"])
        if not self.contest.has_registration:
            raise ValidationError("Энэ тэмцээнд сайтаар бүртгэл авахгүй.")

    def get_serializer_class(self):
        return FORM_SERIALIZERS[self.contest.form_type]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "contest": self.contest}


class MyContestRegistrationsView(APIView):
    """Хэрэглэгч өөрийн бүртгэл, төлбөрийн үлдэгдэл, ая/зохиолын төлөвийг хянана."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        regs = _registrations().main_site().filter(user=request.user)
        return Response([FORM_SERIALIZERS[r.contest.form_type](r).data for r in regs])


class MyContestRegistrationUpdateView(generics.UpdateAPIView):
    """Оролцогч бүртгэлийн хугацаанд өөрийн бүртгэлийн мэдээллийг (баг, холбоо барих, гишүүд) засна."""

    permission_classes = [permissions.IsAuthenticated]
    # Зөвхөн PUT: PATCH-д nested гишүүдийн заавал талбарууд шалгагдахгүй.
    http_method_names = ["put", "options"]

    def get_queryset(self):
        return _registrations().main_site().filter(user=self.request.user)

    def get_object(self):
        if not hasattr(self, "_object"):
            self._object = super().get_object()
        return self._object

    def get_serializer_class(self):
        return FORM_SERIALIZERS[self.get_object().contest.form_type]


class SharedRegistrationView(APIView):
    """Багийн ахлагчийн хуваалцсан холбоосоор бүртгэл, төлбөрийн мэдээллийг нэвтрэхгүйгээр харна."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, token):
        reg = get_object_or_404(_registrations(), share_token=token, contest__is_published=True)
        return Response(shared_registration_data(reg))


class MaterialsUploadView(APIView):
    """Материалын файл байршуулах (тэмцээний material_slots-ийн түлхүүрээр). Эцсийн хугацаанаас өмнө, өөрийн бүртгэлд.

    Хүсэлтийн талбарын нэр = хэсгийн түлхүүр. Сайт файл бүрийг тусдаа хүсэлтээр илгээнэ (nginx 200MB хязгаар).
    """

    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser]

    @transaction.atomic
    def post(self, request, pk):
        reg = get_object_or_404(_registrations().select_for_update(of=("self",)), pk=pk, user=request.user)
        if reg.status == "cancelled":
            raise ValidationError("Цуцлагдсан бүртгэл байна.")
        deadline = reg.contest.materials_deadline
        if deadline and timezone.now() > deadline:
            raise ValidationError("Материал байршуулах хугацаа дууссан.")
        slots = {s["key"]: s for s in reg.contest.material_slots or []}
        uploads = [(slots.get(key), f) for key, f in request.FILES.items()]
        if not uploads:
            raise ValidationError("Илгээх файлаа сонгоно уу.")
        for slot, f in uploads:
            if slot is None:
                raise ValidationError("Энэ тэмцээнд ийм файл авахгүй.")
            check_upload(slot, f)
        existing = {rf.slot: rf for rf in reg.files.all()}
        for slot, f in uploads:
            rf = existing.get(slot["key"]) or RegistrationFile(registration=reg, slot=slot["key"])
            if rf.file:
                rf.file.delete(save=False)
            rf.label = slot["label"]
            rf.file.save(f"{slot['key']}{os.path.splitext(f.name)[1].lower()}", f, save=False)
            rf.save()
        # prefetch-ийн хуучин жагсаалтыг хаяж, хариунд шинэ файлууд харагдана.
        getattr(reg, "_prefetched_objects_cache", {}).pop("files", None)
        # Шинэ файл орвол админ дахин хянана.
        reg.materials_status = MaterialsStatus.SUBMITTED
        reg.materials_note = ""
        reg.materials_submitted_at = timezone.now()
        reg.save()
        return Response(FORM_SERIALIZERS[reg.contest.form_type](reg).data)


MATERIALS_LINK_SALT = "contest-materials-link"
MATERIALS_LINK_MAX_AGE = 5 * 60  # секунд — холбоосыг дармагц татаж эхэлдэг тул богино хангалттай


def _material(reg: ContestRegistration, kind: str):
    rf = reg.files.filter(slot=kind).first()
    if not rf or not rf.file:
        raise ValidationError("Файл байхгүй.")
    return rf


def _serve_material(reg: ContestRegistration, rf: RegistrationFile):
    """Файлыг хадгалах цонхтой татуулна.

    Production-д (MEDIA_X_ACCEL) nginx файлыг дискнээс шууд дамжуулна: gunicorn worker эзлэгдэхгүй,
    Range дэмжинэ (тасарсан татах үргэлжилнэ). Local/test-д Django өөрөө stream хийнэ.
    """
    f = rf.file
    label = next((s["label"] for s in reg.contest.material_slots or [] if s["key"] == rf.slot), rf.label)
    name = f"{reg.team_name}-{label}{os.path.splitext(f.name)[1]}".replace("/", "-").replace("\\", "-")
    if not settings.MEDIA_X_ACCEL:
        return FileResponse(f.open("rb"), as_attachment=True, filename=name)
    response = HttpResponse()
    # Content-Type-г nginx файлын өргөтгөлөөр тавина.
    del response["Content-Type"]
    response["Content-Disposition"] = content_disposition_header(True, name)
    response["X-Accel-Redirect"] = f"/{settings.URL_PREFIX}protected-media/{quote(f.name)}"
    return response


class MaterialsDownloadView(APIView):
    """Материалын файл татах — бүртгэл эзэмшигч, админ эсвэл тэмцээн хариуцагч."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, kind):
        reg = get_object_or_404(ContestRegistration, pk=pk)
        if reg.user_id != request.user.id and not can_manage_contests(request.user):
            raise PermissionDenied()
        return _serve_material(reg, _material(reg, kind))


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
        f = _material(reg, kind).file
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
        rf = reg.files.filter(slot=kind).first()
        if not rf or not rf.file or rf.file.name != data.get("f"):
            raise Http404()
        return _serve_material(reg, rf)
