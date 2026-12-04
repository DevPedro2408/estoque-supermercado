from django.db import models


class Item(models.Model):
    """Um produto do mercado, com controle de estoque e validade."""

    nome = models.CharField(max_length=100)
    # unique=True garante, no banco, que não existam dois itens com o mesmo código
    codigo_barras = models.CharField(max_length=13, unique=True)
    categoria = models.CharField(max_length=50)
    preco = models.DecimalField(max_digits=10, decimal_places=2)
    # PositiveIntegerField não aceita número negativo
    quantidade = models.PositiveIntegerField(default=0)
    validade = models.DateField()

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} ({self.codigo_barras})"
    def estoque_baixo(self):
        return self.quantidade < 10
