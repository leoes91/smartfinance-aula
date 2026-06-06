from django.contrib import admin
from .models import Categoria, Movimentacao


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo")
    list_filter = ("tipo",)
    search_fields = ("nome",)


@admin.register(Movimentacao)
class MovimentacaoAdmin(admin.ModelAdmin):
    list_display = ("descricao", "tipo", "categoria", "valor", "data")
    list_filter = ("tipo", "categoria", "data")
    search_fields = ("descricao",)
    date_hierarchy = "data"