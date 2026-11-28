from rest_framework import serializers

from .maps import map_link
from .models import Event, FaqItem, ProgramItem


class ProgramItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramItem
        fields = ["id", "start_time", "end_time", "title", "description", "stage"]


class FaqItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = FaqItem
        fields = ["id", "question", "answer"]


class EventSerializer(serializers.ModelSerializer):
    program = serializers.SerializerMethodField()
    ticket_types = serializers.SerializerMethodField()
    contests = serializers.SerializerMethodField()
    faq = serializers.SerializerMethodField()
    map_link = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "name", "slug", "date", "start_time", "end_time", "venue", "address", "map_embed", "map_link",
            "date_tba", "venue_tba", "program", "ticket_types", "contests", "faq",
        ]

    def get_map_link(self, obj):
        return map_link(obj.map_embed, obj.venue)

    def get_faq(self, obj):
        return FaqItemSerializer(obj.faq.filter(is_published=True), many=True).data

    def get_program(self, obj):
        return ProgramItemSerializer(obj.program.filter(is_published=True), many=True).data

    def get_ticket_types(self, obj):
        from apps.tickets.serializers import TicketTypeSerializer

        return TicketTypeSerializer(obj.ticket_types.filter(is_active=True), many=True).data

    def get_contests(self, obj):
        from apps.contest.serializers import ContestSerializer

        return ContestSerializer(obj.contests.filter(is_published=True), many=True).data
