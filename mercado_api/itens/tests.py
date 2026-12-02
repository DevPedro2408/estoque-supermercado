from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Item


def dados_validos(**extra):
    """Monta um item válido; passe campos em extra para sobrescrever."""
    dados = {
        "nome": "Arroz 5kg",
        "codigo_barras": "7891234567895",
        "categoria": "Mercearia",
        "preco": "29.90",
        "quantidade": 30,
        "validade": str(timezone.localdate() + timedelta(days=90)),
    }
    dados.update(extra)
    return dados


class ItemAPITests(APITestCase):
    # ----- validações -----
    def test_cria_item_valido(self):
        resp = self.client.post("/api/itens/", dados_validos(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_codigo_barras_precisa_ter_13_digitos(self):
        resp = self.client.post(
            "/api/itens/", dados_validos(codigo_barras="123"), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("codigo_barras", resp.data)

    def test_codigo_barras_precisa_ser_unico(self):
        self.client.post("/api/itens/", dados_validos(), format="json")
        resp = self.client.post("/api/itens/", dados_validos(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_validade_no_passado_e_rejeitada(self):
        ontem = str(timezone.localdate() - timedelta(days=1))
        resp = self.client.post(
            "/api/itens/", dados_validos(validade=ontem), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("validade", resp.data)

    # ----- filtros -----
    def test_filtro_por_categoria(self):
        self.client.post("/api/itens/", dados_validos(), format="json")
        self.client.post(
            "/api/itens/",
            dados_validos(codigo_barras="7891234567896", categoria="Bebidas"),
            format="json",
        )
        resp = self.client.get("/api/itens/?categoria=bebidas")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["categoria"], "Bebidas")

    def test_filtro_estoque_baixo(self):
        self.client.post("/api/itens/", dados_validos(quantidade=30), format="json")
        self.client.post(
            "/api/itens/",
            dados_validos(codigo_barras="7891234567896", quantidade=3),
            format="json",
        )
        resp = self.client.get("/api/itens/?estoque_baixo=true")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["quantidade"], 3)

    # ----- ação repor -----
    def test_repor_soma_ao_estoque(self):
        item = Item.objects.create(
            nome="Leite",
            codigo_barras="7891234567897",
            categoria="Laticínios",
            preco="5.50",
            quantidade=4,
            validade=timezone.localdate() + timedelta(days=10),
        )
        resp = self.client.post(
            f"/api/itens/{item.id}/repor/", {"quantidade": 20}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["quantidade"], 24)

    def test_repor_rejeita_quantidade_nao_positiva(self):
        item = Item.objects.create(
            nome="Leite",
            codigo_barras="7891234567897",
            categoria="Laticínios",
            preco="5.50",
            quantidade=4,
            validade=timezone.localdate() + timedelta(days=10),
        )
        for valor in (0, -5):
            resp = self.client.post(
                f"/api/itens/{item.id}/repor/", {"quantidade": valor}, format="json"
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
