from django.contrib import admin
from .models import Movimentacao


@admin.register(Movimentacao)
class MovimentacaoAdmin(admin.ModelAdmin):
    list_display = ("descricao", "tipo", "valor", "data")
    list_filter = ("tipo", "data")
    search_fields = ("descricao",)