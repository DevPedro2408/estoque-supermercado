from django.db import models


class Item(models.Model):
    """Um produto do mercado, com controle de estoque e validade."""

    nome = models.CharField(max_length=100)
    # unique=True garante, no banco, que não existam dois itens com o mesmo código
    codigo_barras = models.CharField(
        max_length=13,
        unique=True,
        error_messages={"unique": "Já existe um item com esse código de barras."},
    )
    categoria = models.CharField(max_length=50)
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    # PositiveIntegerField não aceita número negativo
    quantidade = models.PositiveIntegerField(default=0)
    validade = models.DateField()
    # BooleanField: permite "desativar" um item sem apagá-lo
    ativo = models.BooleanField(default=True)
    # auto_now_add: preenchido sozinho na criação, o usuário não envia
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.codigo_barras})"
