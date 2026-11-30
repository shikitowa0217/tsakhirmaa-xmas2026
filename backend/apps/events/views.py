from rest_framework.response import Response
from rest_framework.views import APIView

from .live import content_version
from .serializers import EventSerializer
from .services import bank_info, current_event


class CurrentEventView(APIView):
    def get(self, request):
        data = EventSerializer(current_event()).data
        data["payment"] = bank_info()
        return Response(data)


class ContentVersionView(APIView):
    """Нээлттэй хуудсууд ~20 секунд тутам асуудаг жижиг endpoint (components/LiveUpdates.tsx).

    Anon throttle (120/цаг)-д тоологдвол бусад хүсэлтийг хаах тул throttle-гүй; DB cache-ээс нэг мөр уншина.
    """

    throttle_classes = []
    authentication_classes = []

    def get(self, request):
        res = Response({"v": content_version()})
        res["Cache-Control"] = "no-store"
        return res
