from django.contrib import admin

from .models import Event, FaqItem, ProgramItem


class ProgramItemInline(admin.TabularInline):
    model = ProgramItem
    extra = 1


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["name", "date", "start_time", "end_time", "date_tba"]
    # Байршил кодонд тогтмол (apps/events/venue.py) — энд засахад сайтад нөлөөлөхгүй.
    exclude = ["venue", "address", "venue_en", "address_en", "map_embed", "venue_tba"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [ProgramItemInline]


@admin.register(ProgramItem)
class ProgramItemAdmin(admin.ModelAdmin):
    list_display = ["start_time", "end_time", "title", "stage", "event", "is_published"]
    list_filter = ["event", "stage", "is_published"]
    list_editable = ["is_published"]


@admin.register(FaqItem)
class FaqItemAdmin(admin.ModelAdmin):
    list_display = ["question", "position", "is_published"]
    list_editable = ["position", "is_published"]
