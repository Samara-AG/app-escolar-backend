from django.contrib import admin
from django.utils.html import format_html
from sistema_escolar_backend.models import *


@admin.register(Administradores)
@admin.register(Maestros)
@admin.register(Alumnos)

class ProfilesAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "creation", "update")
    search_fields = ("user__username", "user__email", "user__first_name", "user__last_name")