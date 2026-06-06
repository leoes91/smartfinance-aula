from django.contrib import admin
from .models import Categoria, Movimentacao


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "tipo")
    list_filter = ("tipo",)
    search_fields = ("nome",)


@admin.register(Movimentacao)
class MovimentacaoAdmin(admin.ModelAdmin):
    list_display = ("descricao", "usuario", "tipo", "categoria", "valor", "data")
    list_filter = ("usuario", "tipo", "categoria", "data")
    search_fields = ("descricao", "usuario__username")
    date_hierarchy = "data"