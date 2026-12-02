from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ItemViewSet

# O router gera sozinho as rotas:
#   /itens/           (GET lista, POST cria)
#   /itens/{id}/      (GET, PUT, PATCH, DELETE)
#   /itens/{id}/repor/ (POST, por causa do @action)
router = DefaultRouter()
router.register("itens", ItemViewSet, basename="item")

urlpatterns = [
    path("", include(router.urls)),
]
