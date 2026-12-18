from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CategoriaViewSet,
    FornecedorViewSet,
    ItemViewSet,
    MovimentacaoEstoqueViewSet,
    resumo,
)

# O router gera sozinho as rotas de cada recurso, por exemplo:
#   /itens/            (GET lista, POST cria)
#   /itens/{id}/       (GET, PUT, PATCH, DELETE)
#   /itens/{id}/repor/ (POST, por causa do @action)
# e o mesmo para /categorias/, /fornecedores/ e /movimentacoes/.
router = DefaultRouter()
router.register("itens", ItemViewSet, basename="item")
router.register("categorias", CategoriaViewSet, basename="categoria")
router.register("fornecedores", FornecedorViewSet, basename="fornecedor")
router.register("movimentacoes", MovimentacaoEstoqueViewSet, basename="movimentacao")

urlpatterns = [
    # IMPORTANTE: a rota "resumo" vem ANTES do router.
    # Se viesse depois, o router entenderia "resumo" como se fosse um {id}.
    path("itens/resumo/", resumo, name="item-resumo"),
    path("", include(router.urls)),
]
