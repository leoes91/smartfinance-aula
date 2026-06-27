from django.contrib import admin

from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "description",
        "amount",
        "date",
        "category",
        "type",
        "user",
        "created_at",
    )
    list_filter = ("type", "category", "date", "user")
    search_fields = ("description", "category", "user__username")
