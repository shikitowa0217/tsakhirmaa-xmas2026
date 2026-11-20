from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


class UserCreationForm(forms.ModelForm):
    password = forms.CharField(label="Нууц үг", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["email", "phone", "full_name"]

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = UserCreationForm
    ordering = ["-date_joined"]
    list_display = ["email", "phone", "full_name", "is_staff", "is_contest_manager", "is_gate_staff", "date_joined"]
    search_fields = ["email", "phone", "full_name"]
    list_filter = ["is_staff", "is_contest_manager", "is_gate_staff", "is_active"]
    fieldsets = [
        (None, {"fields": ["email", "phone", "full_name", "password"]}),
        ("Эрх", {"fields": ["is_active", "is_staff", "is_contest_manager", "is_gate_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Огноо", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"fields": ["email", "phone", "full_name", "password"]})]
