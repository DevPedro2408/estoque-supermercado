from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from .models import Categoria, Fornecedor, Item, MovimentacaoEstoque


def mensagens_fk(nome, artigo):
    """Mensagens claras para uma chave estrangeira inválida (erro 400).

    Exemplo: mensagens_fk("categoria", "a") -> "Não existe categoria com id 99."
    """
    return {
        "does_not_exist": f"Não existe {nome} com id {{pk_value}}.",
        "incorrect_type": f"Informe o id numérico d{artigo} {nome}.",
        "required": f"Informe o id d{artigo} {nome}.",
        "null": f"Informe o id d{artigo} {nome}.",
    }


# ======================================================================
# Categoria
# ======================================================================
class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nome", "descricao", "corredor", "ativa"]
        read_only_fields = ["id"]

    def validate_nome(self, value):
        return value.strip()


# ======================================================================
# Fornecedor
# ======================================================================
class FornecedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fornecedor
        fields = ["id", "razao_social", "cnpj", "telefone", "prazo_entrega_dias"]
        read_only_fields = ["id"]

    # Regra: CNPJ com exatamente 14 dígitos (sem pontos, barra ou traço).
    # A regra "único" vem do model (unique=True).
    def validate_cnpj(self, value):
        if not value.isdigit() or len(value) != 14:
            raise serializers.ValidationError(
                "O CNPJ deve ter exatamente 14 dígitos numéricos (sem pontuação)."
            )
        return value


# ======================================================================
# Item (recurso principal)
# ======================================================================
class ItemSerializer(serializers.ModelSerializer):
    # nomes só para leitura, para facilitar quem consome a API
    categoria_nome = serializers.CharField(source="categoria.nome", read_only=True)
    fornecedor_nome = serializers.CharField(
        source="fornecedor.razao_social", read_only=True
    )

    class Meta:
        model = Item
        # fields explícitos (sem "__all__")
        fields = [
            "id",
            "nome",
            "codigo_barras",
            "categoria",
            "categoria_nome",
            "fornecedor",
            "fornecedor_nome",
            "preco",
            "quantidade",
            "validade",
            "ativo",
            "criado_em",
        ]
        # campos que o servidor preenche: o cliente não consegue enviar
        read_only_fields = ["id", "criado_em", "categoria_nome", "fornecedor_nome"]
        # categoria e fornecedor são enviados e devolvidos como id.
        # Um id que não existe devolve 400 com estas mensagens.
        extra_kwargs = {
            "categoria": {"error_messages": mensagens_fk("categoria", "a")},
            "fornecedor": {"error_messages": mensagens_fk("fornecedor", "o")},
        }

    # ---------- Validação 1: código de barras ----------
    # Regra: exatamente 13 dígitos numéricos.
    # A regra "único" vem do model (unique=True): o DRF adiciona sozinho
    # um UniqueValidator e devolve erro 400.
    def validate_codigo_barras(self, value):
        if not value.isdigit() or len(value) != 13:
            raise serializers.ValidationError(
                "O código de barras deve ter exatamente 13 dígitos numéricos."
            )
        return value

    # ---------- Validação 2: validade ----------
    # Regra: não pode estar no passado AO CADASTRAR.
    # self.instance é None quando estamos criando; ao editar um item
    # já existente (PUT/PATCH) ele tem valor, então a regra não se aplica.
    def validate_validade(self, value):
        if self.instance is None and value < timezone.localdate():
            raise serializers.ValidationError(
                "A validade não pode estar no passado."
            )
        return value

    # Validação extra (bônus): preço precisa ser maior que zero
    def validate_preco(self, value):
        if value <= 0:
            raise serializers.ValidationError("O preço deve ser maior que zero.")
        return value

    # Regra: não dá para colocar um item numa categoria desativada
    # (um item que já estava nela pode continuar).
    def validate_categoria(self, value):
        mudou = self.instance is None or self.instance.categoria_id != value.id
        if mudou and not value.ativa:
            raise serializers.ValidationError(
                f"A categoria '{value.nome}' está inativa."
            )
        return value


class ReporEstoqueSerializer(serializers.Serializer):
    """Valida o corpo da ação /repor/: { "quantidade": 20 }"""

    # min_value=1 rejeita zero e números negativos
    quantidade = serializers.IntegerField(
        min_value=1,
        error_messages={
            "min_value": "A quantidade a repor deve ser um número positivo.",
            "invalid": "A quantidade deve ser um número inteiro.",
            "required": "Informe a quantidade a repor.",
        },
    )


# ======================================================================
# MovimentacaoEstoque (histórico de entradas, saídas e ajustes)
# ======================================================================
class MovimentacaoEstoqueSerializer(serializers.ModelSerializer):
    item_nome = serializers.CharField(source="item.nome", read_only=True)
    # estoque do item depois da movimentação (só leitura)
    estoque_atual = serializers.IntegerField(source="item.quantidade", read_only=True)

    class Meta:
        model = MovimentacaoEstoque
        fields = [
            "id",
            "item",
            "item_nome",
            "tipo",
            "quantidade",
            "motivo",
            "data_hora",
            "estoque_atual",
        ]
        read_only_fields = ["id", "item_nome", "data_hora", "estoque_atual"]
        extra_kwargs = {
            "item": {"error_messages": mensagens_fk("item", "o")},
            "tipo": {
                "error_messages": {
                    "invalid_choice": "Tipo inválido: use entrada, saida ou ajuste."
                }
            },
        }

    def validate(self, attrs):
        # Uma movimentação já registrada é histórico: só o motivo pode mudar.
        if self.instance is not None:
            for campo in ("item", "tipo", "quantidade"):
                if campo in attrs and attrs[campo] != getattr(self.instance, campo):
                    raise serializers.ValidationError(
                        {
                            campo: "Não é possível alterar uma movimentação já "
                            "registrada. Registre um ajuste em vez disso."
                        }
                    )
        return attrs

    # Regra de negócio: registrar a movimentação atualiza o estoque do item.
    # A regra fica no model (MovimentacaoEstoque.registrar), usada também pelo admin.
    def create(self, validated_data):
        movimentacao = MovimentacaoEstoque(**validated_data)
        try:
            movimentacao.registrar()
        except DjangoValidationError as erro:
            raise serializers.ValidationError(erro.message_dict)
        return movimentacao
