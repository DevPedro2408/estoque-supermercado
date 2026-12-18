from django.core.exceptions import ValidationError
from django.db import models, transaction


class Categoria(models.Model):
    """Seção do mercado (Mercearia, Bebidas, Laticínios...)."""

    nome = models.CharField(
        max_length=60,
        unique=True,
        error_messages={"unique": "Já existe uma categoria com esse nome."},
    )
    descricao = models.TextField(blank=True)
    corredor = models.CharField(max_length=10)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Fornecedor(models.Model):
    """Empresa que entrega os produtos ao mercado."""

    razao_social = models.CharField(max_length=150)
    cnpj = models.CharField(
        max_length=14,
        unique=True,
        error_messages={"unique": "Já existe um fornecedor com esse CNPJ."},
    )
    telefone = models.CharField(max_length=15)
    prazo_entrega_dias = models.PositiveIntegerField()

    class Meta:
        ordering = ["razao_social"]
        verbose_name_plural = "fornecedores"

    def __str__(self):
        return f"{self.razao_social} ({self.cnpj})"


class Item(models.Model):
    """Um produto do mercado, com controle de estoque e validade."""

    nome = models.CharField(max_length=100)
    # unique=True garante, no banco, que não existam dois itens com o mesmo código
    codigo_barras = models.CharField(
        max_length=13,
        unique=True,
        error_messages={"unique": "Já existe um item com esse código de barras."},
    )
    # PROTECT: não deixa apagar uma categoria que ainda tem itens.
    # related_name: categoria.itens.all() lista os itens da categoria.
    categoria = models.ForeignKey(
        Categoria, on_delete=models.PROTECT, related_name="itens"
    )
    # PROTECT: não deixa apagar um fornecedor que ainda fornece itens.
    fornecedor = models.ForeignKey(
        Fornecedor, on_delete=models.PROTECT, related_name="itens"
    )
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
        verbose_name_plural = "itens"

    def __str__(self):
        return f"{self.nome} ({self.codigo_barras})"


class MovimentacaoEstoque(models.Model):
    """Cada entrada, saída ou ajuste de estoque de um item (histórico)."""

    class Tipo(models.TextChoices):
        ENTRADA = "entrada", "Entrada"
        SAIDA = "saida", "Saída"
        AJUSTE = "ajuste", "Ajuste"

    # PROTECT: um item com histórico de movimentações não pode ser apagado
    # (o histórico se perderia). Para tirar de linha, use ativo=False.
    item = models.ForeignKey(
        Item, on_delete=models.PROTECT, related_name="movimentacoes"
    )
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    # entrada/saída: quanto entrou ou saiu. ajuste: a nova quantidade contada.
    quantidade = models.PositiveIntegerField()
    data_hora = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=150)

    class Meta:
        ordering = ["-data_hora", "-id"]
        verbose_name = "movimentação de estoque"
        verbose_name_plural = "movimentações de estoque"

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.quantidade} - {self.item.nome}"

    def calcular_novo_estoque(self, estoque_atual):
        """Devolve o estoque do item depois desta movimentação.

        entrada: soma    saida: subtrai    ajuste: vira a quantidade contada
        Levanta ValidationError se a movimentação não for possível.
        """
        if self.tipo != self.Tipo.AJUSTE and not self.quantidade:
            raise ValidationError(
                {"quantidade": "A quantidade de entrada ou saída deve ser maior que zero."}
            )
        if self.tipo == self.Tipo.ENTRADA:
            return estoque_atual + self.quantidade
        if self.tipo == self.Tipo.SAIDA:
            if self.quantidade > estoque_atual:
                raise ValidationError(
                    {
                        "quantidade": f"Estoque insuficiente: o item tem "
                        f"{estoque_atual} unidade(s)."
                    }
                )
            return estoque_atual - self.quantidade
        return self.quantidade

    def clean(self):
        # Chamado pelos formulários do admin: mostra o erro na tela
        # em vez de deixar a movimentação ser salva.
        super().clean()
        if self.pk is None and self.item_id and self.tipo and self.quantidade is not None:
            self.calcular_novo_estoque(self.item.quantidade)

    def registrar(self):
        """Salva uma movimentação NOVA e atualiza o estoque do item.

        Usado pela API e pelo admin, para a regra ficar num lugar só.
        """
        if self.pk is not None:
            raise ValueError("Esta movimentação já foi registrada.")
        with transaction.atomic():
            # select_for_update trava o item até o fim da transação,
            # para duas movimentações ao mesmo tempo não se atrapalharem
            item = Item.objects.select_for_update().get(pk=self.item_id)
            item.quantidade = self.calcular_novo_estoque(item.quantidade)
            item.save(update_fields=["quantidade"])
            self.item = item
            self.save()
