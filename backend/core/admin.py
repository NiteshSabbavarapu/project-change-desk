from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Alert, Change, Comparison, DocumentVersion, Organisation, Project,
    ReviewDecision, User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "organisation", "role", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("Organisation", {"fields": ("organisation", "role")}),
    )


admin.site.register(
    [Organisation, Project, DocumentVersion, Comparison, Change,
     ReviewDecision, Alert]
)
