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


def criar_item(**extra):
    """Cria direto no banco (sem passar pelo serializer)."""
    campos = {
        "nome": "Leite",
        "codigo_barras": "7891234567897",
        "categoria": "Laticínios",
        "preco": "5.50",
        "quantidade": 4,
        "validade": timezone.localdate() + timedelta(days=10),
    }
    campos.update(extra)
    return Item.objects.create(**campos)


class ValidacoesTests(APITestCase):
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


class CrudTests(APITestCase):
    """Os 6 verbos e os status codes de erro (400, 404, 405)."""

    def test_get_lista_200(self):
        resp = self.client.get("/api/itens/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_get_detalhe_200(self):
        item = criar_item()
        resp = self.client.get(f"/api/itens/{item.id}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_put_substitui_200(self):
        item = criar_item()
        dados = dados_validos(codigo_barras=item.codigo_barras, nome="Leite Integral")
        resp = self.client.put(f"/api/itens/{item.id}/", dados, format="json")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["nome"], "Leite Integral")

    def test_patch_altera_parcialmente_200(self):
        item = criar_item()
        resp = self.client.patch(
            f"/api/itens/{item.id}/", {"quantidade": 99}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["quantidade"], 99)

    def test_delete_204(self):
        item = criar_item()
        resp = self.client.delete(f"/api/itens/{item.id}/")
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_id_inexistente_404(self):
        resp = self.client.get("/api/itens/9999/")
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_verbo_nao_permitido_405(self):
        # a rota da lista não aceita DELETE
        resp = self.client.delete("/api/itens/")
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class FiltrosTests(APITestCase):
    def test_filtro_por_categoria(self):
        criar_item(categoria="Mercearia", codigo_barras="7891234567895")
        criar_item(categoria="Bebidas", codigo_barras="7891234567896")
        resp = self.client.get("/api/itens/?categoria=bebidas")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["categoria"], "Bebidas")

    def test_filtro_estoque_baixo(self):
        criar_item(quantidade=30, codigo_barras="7891234567895")
        criar_item(quantidade=3, codigo_barras="7891234567896")
        resp = self.client.get("/api/itens/?estoque_baixo=true")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["quantidade"], 3)

    def test_busca_por_nome(self):
        criar_item(nome="Arroz", codigo_barras="7891234567895")
        criar_item(nome="Feijão", codigo_barras="7891234567896")
        resp = self.client.get("/api/itens/?search=arroz")
        self.assertEqual(len(resp.data), 1)

    def test_ordenacao_por_preco(self):
        criar_item(preco="9.00", codigo_barras="7891234567895")
        criar_item(preco="2.00", codigo_barras="7891234567896")
        resp = self.client.get("/api/itens/?ordering=preco")
        self.assertEqual(resp.data[0]["preco"], "2.00")


class ReporTests(APITestCase):
    def test_repor_soma_ao_estoque(self):
        item = criar_item(quantidade=4)
        resp = self.client.post(
            f"/api/itens/{item.id}/repor/", {"quantidade": 20}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["quantidade"], 24)

    def test_repor_rejeita_quantidade_nao_positiva(self):
        item = criar_item()
        for valor in (0, -5):
            resp = self.client.post(
                f"/api/itens/{item.id}/repor/", {"quantidade": valor}, format="json"
            )
            self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_repor_item_inexistente_404(self):
        resp = self.client.post(
            "/api/itens/9999/repor/", {"quantidade": 5}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class ResumoTests(APITestCase):
    def test_resumo_conta_estoque_baixo_e_validade(self):
        hoje = timezone.localdate()
        # estoque baixo e vencendo em 10 dias
        criar_item(codigo_barras="7891234567891", quantidade=3, preco="10.00",
                   validade=hoje + timedelta(days=10))
        # tudo certo
        criar_item(codigo_barras="7891234567892", quantidade=50, preco="10.00",
                   validade=hoje + timedelta(days=90))
        # já vencido
        criar_item(codigo_barras="7891234567893", quantidade=20, preco="10.00",
                   validade=hoje - timedelta(days=1))

        resp = self.client.get("/api/itens/resumo/")

        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["total_itens"], 3)
        self.assertEqual(resp.data["estoque_baixo"], 1)
        self.assertEqual(resp.data["vencidos"], 1)
        self.assertEqual(resp.data["vencendo_em_30_dias"], 1)
        self.assertEqual(float(resp.data["valor_total_estoque"]), 730.0)

    def test_resumo_nao_aceita_post_405(self):
        resp = self.client.post("/api/itens/resumo/", {}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
