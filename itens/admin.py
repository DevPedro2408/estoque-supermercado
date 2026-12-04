from django.contrib import admin

from .models import Item


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    # colunas mostradas na lista
    list_display = (
        "nome",
        "codigo_barras",
        "categoria",
        "preco",
        "quantidade",
        "validade",
        "ativo",
    )
    # filtros na barra lateral
    list_filter = ("categoria", "ativo", "validade")
    # campo de busca no topo
    search_fields = ("nome", "codigo_barras")
