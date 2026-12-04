from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ItemViewSet, resumo

# O router gera sozinho as rotas:
#   /itens/            (GET lista, POST cria)
#   /itens/{id}/       (GET, PUT, PATCH, DELETE)
#   /itens/{id}/repor/ (POST, por causa do @action)
router = DefaultRouter()
router.register("itens", ItemViewSet, basename="item")

urlpatterns = [
    # IMPORTANTE: a rota "resumo" vem ANTES do router.
    # Se viesse depois, o router entenderia "resumo" como se fosse um {id}.
    path("itens/resumo/", resumo, name="item-resumo"),
    path("", include(router.urls)),
]
