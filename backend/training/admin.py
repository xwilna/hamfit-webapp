from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Exercise, PlanTemplate, Prescription, TemplateDay, User


class CreateUserForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["email", "phone", "full_name"]


class ChangeUserForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User


@admin.register(User)
class HamFitUserAdmin(UserAdmin):
    form = ChangeUserForm
    add_form = CreateUserForm
    ordering = ["email"]
    list_display = ["email", "full_name", "is_staff", "email_verified"]
    search_fields = ["email", "phone", "full_name"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Account", {"fields": ["full_name", "phone", "email_verified"]}),
        ("Permissions", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"fields": ["email", "phone", "full_name", "password1", "password2"]}),
    ]


@admin.register(Exercise)
class ExerciseAdmin(admin.ModelAdmin):
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}


class DayInline(admin.TabularInline):
    model = TemplateDay
    extra = 0
    show_change_link = True


@admin.register(PlanTemplate)
class PlanTemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "version", "priority", "approved", "demo"]
    list_filter = ["approved", "demo", "place", "goal", "level"]
    inlines = [DayInline]


class PrescriptionInline(admin.TabularInline):
    model = Prescription
    extra = 0
    autocomplete_fields = ["exercise"]


@admin.register(TemplateDay)
class TemplateDayAdmin(admin.ModelAdmin):
    list_display = ["title", "template", "day_offset", "estimated_minutes"]
    inlines = [PrescriptionInline]
