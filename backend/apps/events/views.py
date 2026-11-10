from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import EventSerializer
from .services import bank_info, current_event


class CurrentEventView(APIView):
    def get(self, request):
        data = EventSerializer(current_event()).data
        data["payment"] = bank_info()
        return Response(data)
