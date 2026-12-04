from django.contrib import admin
from .models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('nome', 'preco', 'quantidade')
    list_filter = ('preco', 'quantidade')
    search_fields = ('nome',)