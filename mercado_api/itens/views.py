from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Item
from .serializers import ItemSerializer, ReporEstoqueSerializer

# Abaixo desse valor o item é considerado com "estoque baixo"
LIMITE_ESTOQUE_BAIXO = 10


class ItemViewSet(viewsets.ModelViewSet):
    """CRUD completo de itens: list, create, retrieve, update, destroy."""

    queryset = Item.objects.all()
    serializer_class = ItemSerializer

    # ---------- Filtros via query string (só na listagem) ----------
    #   GET /api/itens/?categoria=Bebidas
    #   GET /api/itens/?estoque_baixo=true
    #   GET /api/itens/?categoria=Bebidas&estoque_baixo=true
    def get_queryset(self):
        queryset = super().get_queryset()

        if self.action == "list":
            categoria = self.request.query_params.get("categoria")
            if categoria:
                # iexact = ignora maiúsculas/minúsculas
                queryset = queryset.filter(categoria__iexact=categoria)

            estoque_baixo = self.request.query_params.get("estoque_baixo", "")
            if estoque_baixo.lower() == "true":
                queryset = queryset.filter(quantidade__lt=LIMITE_ESTOQUE_BAIXO)

        return queryset

    # ---------- Ação extra: repor estoque ----------
    # POST /api/itens/{id}/repor/   corpo: { "quantidade": 20 }
    @action(detail=True, methods=["post"])
    def repor(self, request, pk=None):
        item = self.get_object()  # devolve 404 se o id não existir

        serializer = ReporEstoqueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # 400 se for inválido

        # Regra de negócio: soma a quantidade recebida ao estoque atual
        item.quantidade += serializer.validated_data["quantidade"]
        item.save(update_fields=["quantidade"])

        return Response(ItemSerializer(item).data)
