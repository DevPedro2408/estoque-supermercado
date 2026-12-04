from datetime import timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone
from rest_framework import filters, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import Item
from .serializers import ItemSerializer, ReporEstoqueSerializer

# Abaixo desse valor o item é considerado com "estoque baixo"
LIMITE_ESTOQUE_BAIXO = 10


# ======================================================================
# Estilo 1: ModelViewSet (CRUD completo com poucas linhas)
# ======================================================================
class ItemViewSet(viewsets.ModelViewSet):
    """list, create, retrieve, update (PUT), partial_update (PATCH) e destroy."""

    queryset = Item.objects.all()
    serializer_class = ItemSerializer

    # Extras: busca (?search=arroz) e ordenação (?ordering=preco ou -preco)
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nome", "codigo_barras"]
    ordering_fields = ["nome", "preco", "quantidade", "validade"]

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


# ======================================================================
# Estilo 2: @api_view (função simples, sem router)
# GET /api/itens/resumo/  -> responde "o que está acabando e vencendo"
# ======================================================================
@api_view(["GET"])  # qualquer outro verbo devolve 405 automaticamente
def resumo(request):
    hoje = timezone.localdate()
    em_30_dias = hoje + timedelta(days=30)
    itens = Item.objects.all()

    # preço x quantidade de cada item, somado
    valor_total = itens.aggregate(
        total=Sum(
            ExpressionWrapper(
                F("preco") * F("quantidade"),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            )
        )
    )["total"] or Decimal("0.00")

    return Response(
        {
            "total_itens": itens.count(),
            "estoque_baixo": itens.filter(quantidade__lt=LIMITE_ESTOQUE_BAIXO).count(),
            "vencidos": itens.filter(validade__lt=hoje).count(),
            "vencendo_em_30_dias": itens.filter(
                validade__gte=hoje, validade__lte=em_30_dias
            ).count(),
            "valor_total_estoque": valor_total,
        }
    )
