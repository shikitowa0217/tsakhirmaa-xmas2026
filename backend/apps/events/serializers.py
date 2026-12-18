from rest_framework import serializers

from .models import Event, FaqItem, ProgramItem


class ProgramItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramItem
        fields = ["id", "start_time", "end_time", "title", "description", "stage", "title_en", "description_en", "stage_en"]


class FaqItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FaqItem
        fields = ["id", "question", "answer", "question_en", "answer_en"]


class EventSerializer(serializers.ModelSerializer):
    program = serializers.SerializerMethodField()
    ticket_types = serializers.SerializerMethodField()
    contests = serializers.SerializerMethodField()
    faq = serializers.SerializerMethodField()

    class Meta:
        model = Event
        # Байршил энд байхгүй — кодонд тогтмол (apps/events/venue.py, frontend/src/lib/event.ts).
        fields = [
            "name", "slug", "date", "start_time", "end_time",
            "date_tba", "program", "ticket_types", "contests", "faq",
        ]

    def get_faq(self, obj):
        return FaqItemSerializer(obj.faq.filter(is_published=True), many=True).data

    def get_program(self, obj):
        return ProgramItemSerializer(obj.program.filter(is_published=True), many=True).data

    def get_ticket_types(self, obj):
        from apps.tickets.serializers import TicketTypeSerializer

        return TicketTypeSerializer(obj.ticket_types.filter(is_active=True), many=True).data

    def get_contests(self, obj):
        from apps.contest.serializers import ContestSerializer

        return ContestSerializer(obj.contests.main_site().filter(is_published=True), many=True).data
