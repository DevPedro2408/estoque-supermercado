from django.contrib import admin

from .models import Categoria, Fornecedor, Item, MovimentacaoEstoque


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "corredor", "ativa")
    list_filter = ("ativa", "corredor")
    search_fields = ("nome", "descricao")


@admin.register(Fornecedor)
class FornecedorAdmin(admin.ModelAdmin):
    list_display = ("razao_social", "cnpj", "telefone", "prazo_entrega_dias")
    list_filter = ("prazo_entrega_dias",)
    search_fields = ("razao_social", "cnpj")


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    # colunas mostradas na lista
    list_display = (
        "nome",
        "codigo_barras",
        "categoria",
        "fornecedor",
        "preco",
        "quantidade",
        "validade",
        "ativo",
    )
    # filtros na barra lateral
    list_filter = ("categoria", "fornecedor", "ativo", "validade")
    # campo de busca no topo
    search_fields = ("nome", "codigo_barras")


@admin.register(MovimentacaoEstoque)
class MovimentacaoEstoqueAdmin(admin.ModelAdmin):
    list_display = ("data_hora", "item", "tipo", "quantidade", "motivo")
    list_filter = ("tipo", "data_hora")
    search_fields = ("item__nome", "item__codigo_barras", "motivo")

    # Depois de registrada, a movimentação é histórico: só o motivo muda.
    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("item", "tipo", "quantidade", "data_hora")
        return ("data_hora",)

    # Movimentação nova: usa a mesma regra da API, que atualiza o estoque.
    # (Os erros, como estoque insuficiente, aparecem no formulário pelo clean().)
    def save_model(self, request, obj, form, change):
        if change:
            super().save_model(request, obj, form, change)
        else:
            obj.registrar()
