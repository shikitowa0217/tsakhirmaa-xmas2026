from django.contrib import admin

from .models import McpAction, McpConnection


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(McpConnection)
class McpConnectionAdmin(ReadOnlyAdmin):
    """Холболтыг таслахдаа мөрийг устгана."""

    list_display = ["user", "redirect_uri", "created_at", "expires_at"]


@admin.register(McpAction)
class McpActionAdmin(ReadOnlyAdmin):
    list_display = ["created_at", "user", "tool", "arguments", "status_code"]
    list_filter = ["tool", "status_code"]

    def has_delete_permission(self, request, obj=None):
        return False
