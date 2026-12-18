"""Entrega 2: cria Categoria, Fornecedor e MovimentacaoEstoque.

O campo Item.categoria era um texto. Ele passa a ser uma chave estrangeira
para Categoria. Para não perder dados de quem já tinha itens cadastrados:

1. o texto antigo é renomeado para categoria_nome;
2. as chaves estrangeiras são criadas aceitando vazio (null);
3. converter_dados() cria uma Categoria para cada texto antigo e liga os
   itens existentes a ela e a um fornecedor padrão;
4. o texto antigo é removido e as chaves passam a ser obrigatórias.

Em um banco vazio, o passo 3 não faz nada.
"""

import django.db.models.deletion
from django.db import migrations, models


def converter_dados(apps, schema_editor):
    Item = apps.get_model("itens", "Item")
    Categoria = apps.get_model("itens", "Categoria")
    Fornecedor = apps.get_model("itens", "Fornecedor")

    if not Item.objects.exists():
        return

    fornecedor_padrao, _ = Fornecedor.objects.get_or_create(
        cnpj="00000000000000",
        defaults={
            "razao_social": "Fornecedor não informado",
            "telefone": "",
            "prazo_entrega_dias": 0,
        },
    )
    for item in Item.objects.all():
        nome = (item.categoria_nome or "Sem categoria").strip()[:60]
        categoria = Categoria.objects.filter(nome__iexact=nome).first()
        if categoria is None:
            categoria = Categoria.objects.create(nome=nome, corredor="-")
        item.categoria = categoria
        item.fornecedor = fornecedor_padrao
        item.save(update_fields=["categoria", "fornecedor"])


def desfazer_dados(apps, schema_editor):
    Item = apps.get_model("itens", "Item")
    for item in Item.objects.select_related("categoria"):
        item.categoria_nome = item.categoria.nome if item.categoria else ""
        item.save(update_fields=["categoria_nome"])


class Migration(migrations.Migration):

    dependencies = [
        ("itens", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Categoria",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nome", models.CharField(error_messages={"unique": "Já existe uma categoria com esse nome."}, max_length=60, unique=True)),
                ("descricao", models.TextField(blank=True)),
                ("corredor", models.CharField(max_length=10)),
                ("ativa", models.BooleanField(default=True)),
            ],
            options={
                "ordering": ["nome"],
            },
        ),
        migrations.CreateModel(
            name="Fornecedor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("razao_social", models.CharField(max_length=150)),
                ("cnpj", models.CharField(error_messages={"unique": "Já existe um fornecedor com esse CNPJ."}, max_length=14, unique=True)),
                ("telefone", models.CharField(max_length=15)),
                ("prazo_entrega_dias", models.PositiveIntegerField()),
            ],
            options={
                "ordering": ["razao_social"],
                "verbose_name_plural": "fornecedores",
            },
        ),
        migrations.AlterModelOptions(
            name="item",
            options={"ordering": ["nome"], "verbose_name_plural": "itens"},
        ),
        # 1. guarda o texto antigo com outro nome
        migrations.RenameField(
            model_name="item",
            old_name="categoria",
            new_name="categoria_nome",
        ),
        # 2. chaves estrangeiras, ainda aceitando vazio
        migrations.AddField(
            model_name="item",
            name="categoria",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="itens", to="itens.categoria"),
        ),
        migrations.AddField(
            model_name="item",
            name="fornecedor",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="itens", to="itens.fornecedor"),
        ),
        # 3. converte os itens que já existiam
        migrations.RunPython(converter_dados, desfazer_dados),
        # 4. remove o texto antigo e torna as chaves obrigatórias
        migrations.RemoveField(
            model_name="item",
            name="categoria_nome",
        ),
        migrations.AlterField(
            model_name="item",
            name="categoria",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="itens", to="itens.categoria"),
        ),
        migrations.AlterField(
            model_name="item",
            name="fornecedor",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="itens", to="itens.fornecedor"),
        ),
        migrations.CreateModel(
            name="MovimentacaoEstoque",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(choices=[("entrada", "Entrada"), ("saida", "Saída"), ("ajuste", "Ajuste")], max_length=10)),
                ("quantidade", models.PositiveIntegerField()),
                ("data_hora", models.DateTimeField(auto_now_add=True)),
                ("motivo", models.CharField(max_length=150)),
                ("item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="movimentacoes", to="itens.item")),
            ],
            options={
                "verbose_name": "movimentação de estoque",
                "verbose_name_plural": "movimentações de estoque",
                "ordering": ["-data_hora", "-id"],
            },
        ),
    ]
