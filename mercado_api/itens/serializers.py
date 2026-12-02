from django.utils import timezone
from rest_framework import serializers

from .models import Item


class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Item
        fields = [
            "id",
            "nome",
            "codigo_barras",
            "categoria",
            "preco",
            "quantidade",
            "validade",
        ]

    # ---------- Validação 1: código de barras ----------
    # Regra: exatamente 13 dígitos numéricos.
    # A regra "único" vem de graça: como o campo do model tem unique=True,
    # o DRF adiciona sozinho um UniqueValidator e devolve erro 400.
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


class ReporEstoqueSerializer(serializers.Serializer):
    """Valida o corpo da ação /repor/: { "quantidade": 20 }"""

    # min_value=1 rejeita zero e números negativos
    quantidade = serializers.IntegerField(min_value=1)
