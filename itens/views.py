from datetime import timedelta
from decimal import Decimal

from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone
from rest_framework import filters, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Categoria, Fornecedor, Item, MovimentacaoEstoque
from .serializers import (
    CategoriaSerializer,
    FornecedorSerializer,
    ItemSerializer,
    MovimentacaoEstoqueSerializer,
    ReporEstoqueSerializer,
)

# Abaixo desse valor o item é considerado com "estoque baixo"
LIMITE_ESTOQUE_BAIXO = 10


def id_do_filtro(request, parametro):
    """Lê um id numérico da query string (?fornecedor=1).

    Devolve None se o parâmetro não veio e 400 se ele não for um número.
    """
    valor = request.query_params.get(parametro)
    if not valor:
        return None
    if not valor.isdigit():
        raise ValidationError({parametro: f"Use o id numérico: ?{parametro}=1"})
    return int(valor)


# ======================================================================
# Estilo 1: ModelViewSet (CRUD completo com poucas linhas)
# ======================================================================
class ItemViewSet(viewsets.ModelViewSet):
    """list, create, retrieve, update (PUT), partial_update (PATCH) e destroy."""

    # select_related: busca categoria e fornecedor na mesma consulta
    queryset = Item.objects.select_related("categoria", "fornecedor")
    serializer_class = ItemSerializer

    # Extras: busca (?search=arroz) e ordenação (?ordering=preco ou -preco)
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nome", "codigo_barras"]
    ordering_fields = ["nome", "preco", "quantidade", "validade"]

    # ---------- Filtros via query string (só na listagem) ----------
    #   GET /api/itens/?categoria=1          (id da categoria)
    #   GET /api/itens/?categoria=Bebidas    (nome da categoria também funciona)
    #   GET /api/itens/?fornecedor=2
    #   GET /api/itens/?estoque_baixo=true
    #   Os filtros podem ser combinados.
    def get_queryset(self):
        queryset = super().get_queryset()

        if self.action == "list":
            categoria = self.request.query_params.get("categoria")
            if categoria:
                if categoria.isdigit():
                    queryset = queryset.filter(categoria_id=categoria)
                else:
                    # iexact = ignora maiúsculas/minúsculas
                    queryset = queryset.filter(categoria__nome__iexact=categoria)

            fornecedor = id_do_filtro(self.request, "fornecedor")
            if fornecedor is not None:
                queryset = queryset.filter(fornecedor_id=fornecedor)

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

        # Regra de negócio: a reposição fica registrada no histórico como uma
        # movimentação de entrada, que soma a quantidade ao estoque atual.
        movimentacao = MovimentacaoEstoqueSerializer(
            data={
                "item": item.id,
                "tipo": MovimentacaoEstoque.Tipo.ENTRADA,
                "quantidade": serializer.validated_data["quantidade"],
                "motivo": "Reposição de estoque",
            }
        )
        movimentacao.is_valid(raise_exception=True)
        movimentacao.save()

        item.refresh_from_db()
        return Response(ItemSerializer(item).data)


class CategoriaViewSet(viewsets.ModelViewSet):
    """CRUD de categorias. Apagar uma categoria com itens devolve 409."""

    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["nome", "corredor"]
    ordering_fields = ["nome", "corredor"]

    # GET /api/categorias/?ativa=true
    def get_queryset(self):
        queryset = super().get_queryset()
        ativa = self.request.query_params.get("ativa", "").lower()
        if self.action == "list" and ativa in ("true", "false"):
            queryset = queryset.filter(ativa=(ativa == "true"))
        return queryset


class FornecedorViewSet(viewsets.ModelViewSet):
    """CRUD de fornecedores. Apagar um fornecedor com itens devolve 409."""

    queryset = Fornecedor.objects.all()
    serializer_class = FornecedorSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["razao_social", "cnpj"]
    ordering_fields = ["razao_social", "prazo_entrega_dias"]


class MovimentacaoEstoqueViewSet(viewsets.ModelViewSet):
    """Histórico de entradas, saídas e ajustes.

    Criar uma movimentação atualiza o estoque do item. Depois de criada,
    só o motivo pode ser alterado.
    """

    queryset = MovimentacaoEstoque.objects.select_related("item")
    serializer_class = MovimentacaoEstoqueSerializer
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["data_hora", "quantidade"]

    #   GET /api/movimentacoes/?item=1
    #   GET /api/movimentacoes/?tipo=saida
    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "list":
            item = id_do_filtro(self.request, "item")
            if item is not None:
                queryset = queryset.filter(item_id=item)

            tipo = self.request.query_params.get("tipo")
            if tipo:
                if tipo not in MovimentacaoEstoque.Tipo.values:
                    raise ValidationError(
                        {"tipo": "Tipo inválido: use entrada, saida ou ajuste."}
                    )
                queryset = queryset.filter(tipo=tipo)
        return queryset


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
            # texto com 2 casas decimais ("747.50"), como os outros valores
            # em dinheiro da API (o preço do item também vem assim)
            "valor_total_estoque": f"{valor_total:.2f}",
        }
    )
