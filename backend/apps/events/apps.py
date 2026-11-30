from django.apps import AppConfig


class EventsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.events'

    def ready(self):
        from django.db.models.signals import post_delete, post_save

        from apps.contest.models import Contest
        from apps.tickets.models import TicketType

        from .live import content_changed
        from .models import Event, FaqItem, ProgramItem

        # Сайтад (/api/event/) харагддаг, админаас засагддаг загварууд.
        for model in (Event, ProgramItem, FaqItem, TicketType, Contest):
            post_save.connect(content_changed, sender=model, dispatch_uid=f"live-save-{model.__name__}")
            post_delete.connect(content_changed, sender=model, dispatch_uid=f"live-delete-{model.__name__}")
