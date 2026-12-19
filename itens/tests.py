from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Categoria, Fornecedor, Item, MovimentacaoEstoque


def criar_categoria(nome="Mercearia", **extra):
    campos = {"nome": nome, "descricao": "", "corredor": "A1"}
    campos.update(extra)
    return Categoria.objects.create(**campos)


def criar_fornecedor(cnpj="12345678000190", **extra):
    campos = {
        "razao_social": "Distribuidora Alfa LTDA",
        "cnpj": cnpj,
        "telefone": "11999990000",
        "prazo_entrega_dias": 3,
    }
    campos.update(extra)
    return Fornecedor.objects.create(**campos)


def categoria_padrao():
    return Categoria.objects.filter(nome="Mercearia").first() or criar_categoria()


def fornecedor_padrao():
    return Fornecedor.objects.filter(cnpj="12345678000190").first() or criar_fornecedor()


def dados_validos(**extra):
    """Monta um item válido; passe campos em extra para sobrescrever."""
    dados = {
        "nome": "Arroz 5kg",
        "codigo_barras": "7891234567895",
        "categoria": categoria_padrao().id,
        "fornecedor": fornecedor_padrao().id,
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
        "categoria": categoria_padrao(),
        "fornecedor": fornecedor_padrao(),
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
        self.assertEqual(resp.data["detail"], "Não encontrado.")

    def test_verbo_nao_permitido_405(self):
        # a rota da lista não aceita DELETE
        resp = self.client.delete("/api/itens/")
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class FiltrosTests(APITestCase):
    def test_filtro_por_categoria_id(self):
        mercearia = criar_categoria("Mercearia")
        bebidas = criar_categoria("Bebidas")
        criar_item(categoria=mercearia, codigo_barras="7891234567895")
        criar_item(categoria=bebidas, codigo_barras="7891234567896")
        resp = self.client.get(f"/api/itens/?categoria={bebidas.id}")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["categoria"], bebidas.id)
        self.assertEqual(resp.data[0]["categoria_nome"], "Bebidas")

    def test_filtro_por_categoria_nome(self):
        criar_item(categoria=criar_categoria("Mercearia"), codigo_barras="7891234567895")
        criar_item(categoria=criar_categoria("Bebidas"), codigo_barras="7891234567896")
        resp = self.client.get("/api/itens/?categoria=bebidas")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["categoria_nome"], "Bebidas")

    def test_filtro_por_fornecedor(self):
        outro = criar_fornecedor(cnpj="98765432000110")
        criar_item(codigo_barras="7891234567895")
        criar_item(fornecedor=outro, codigo_barras="7891234567896")
        resp = self.client.get(f"/api/itens/?fornecedor={outro.id}")
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]["fornecedor"], outro.id)

    def test_filtro_por_fornecedor_nao_numerico_400(self):
        resp = self.client.get("/api/itens/?fornecedor=abc")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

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
        # a reposição fica no histórico como uma entrada
        mov = item.movimentacoes.get()
        self.assertEqual(mov.tipo, "entrada")
        self.assertEqual(mov.quantidade, 20)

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
        self.assertEqual(resp.data["valor_total_estoque"], "730.00")

    def test_resumo_nao_aceita_post_405(self):
        resp = self.client.post("/api/itens/resumo/", {}, format="json")
        self.assertEqual(resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)


class ChaveEstrangeiraItemTests(APITestCase):
    """Item envia e devolve categoria e fornecedor como id."""

    def test_cria_e_devolve_ids(self):
        resp = self.client.post("/api/itens/", dados_validos(), format="json")
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["categoria"], categoria_padrao().id)
        self.assertEqual(resp.data["fornecedor"], fornecedor_padrao().id)

    def test_categoria_inexistente_400(self):
        resp = self.client.post(
            "/api/itens/", dados_validos(categoria=9999), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            resp.data["categoria"][0], "Não existe categoria com id 9999."
        )

    def test_fornecedor_inexistente_400(self):
        resp = self.client.post(
            "/api/itens/", dados_validos(fornecedor=9999), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            resp.data["fornecedor"][0], "Não existe fornecedor com id 9999."
        )

    def test_sem_categoria_400(self):
        dados = dados_validos()
        del dados["categoria"]
        resp = self.client.post("/api/itens/", dados, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("categoria", resp.data)

    def test_categoria_inativa_400(self):
        inativa = criar_categoria("Antiga", ativa=False)
        resp = self.client.post(
            "/api/itens/", dados_validos(categoria=inativa.id), format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class CategoriaTests(APITestCase):
    def test_crud_basico(self):
        resp = self.client.post(
            "/api/categorias/",
            {"nome": "Bebidas", "descricao": "Sucos e refrigerantes", "corredor": "B2"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(resp.data["ativa"])
        cid = resp.data["id"]
        self.assertEqual(self.client.get(f"/api/categorias/{cid}/").status_code, 200)
        resp = self.client.patch(
            f"/api/categorias/{cid}/", {"corredor": "B3"}, format="json"
        )
        self.assertEqual(resp.data["corredor"], "B3")
        self.assertEqual(self.client.delete(f"/api/categorias/{cid}/").status_code, 204)

    def test_nome_unico_400(self):
        criar_categoria("Bebidas")
        resp = self.client.post(
            "/api/categorias/", {"nome": "Bebidas", "corredor": "B2"}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("nome", resp.data)

    def test_apagar_categoria_em_uso_409(self):
        item = criar_item()
        resp = self.client.delete(f"/api/categorias/{item.categoria_id}/")
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("em uso", resp.data["detail"])
        self.assertTrue(Categoria.objects.filter(pk=item.categoria_id).exists())

    def test_id_inexistente_404(self):
        self.assertEqual(self.client.get("/api/categorias/9999/").status_code, 404)


class FornecedorTests(APITestCase):
    def test_cria_fornecedor(self):
        resp = self.client.post(
            "/api/fornecedores/",
            {
                "razao_social": "Laticínios Beta SA",
                "cnpj": "11222333000144",
                "telefone": "1133334444",
                "prazo_entrega_dias": 5,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)

    def test_cnpj_invalido_400(self):
        resp = self.client.post(
            "/api/fornecedores/",
            {"razao_social": "X", "cnpj": "11.222.333/0001-44",
             "telefone": "1", "prazo_entrega_dias": 1},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("cnpj", resp.data)

    def test_cnpj_unico_400(self):
        criar_fornecedor(cnpj="11222333000144")
        resp = self.client.post(
            "/api/fornecedores/",
            {"razao_social": "X", "cnpj": "11222333000144",
             "telefone": "1", "prazo_entrega_dias": 1},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_apagar_fornecedor_em_uso_409(self):
        item = criar_item()
        resp = self.client.delete(f"/api/fornecedores/{item.fornecedor_id}/")
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)


class MovimentacaoTests(APITestCase):
    def movimentar(self, item, tipo, quantidade, motivo="Teste"):
        return self.client.post(
            "/api/movimentacoes/",
            {"item": item.id, "tipo": tipo, "quantidade": quantidade, "motivo": motivo},
            format="json",
        )

    def test_entrada_saida_e_ajuste_atualizam_estoque(self):
        item = criar_item(quantidade=10)
        resp = self.movimentar(item, "entrada", 5)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["estoque_atual"], 15)
        self.assertEqual(self.movimentar(item, "saida", 3).data["estoque_atual"], 12)
        self.assertEqual(self.movimentar(item, "ajuste", 7).data["estoque_atual"], 7)
        item.refresh_from_db()
        self.assertEqual(item.quantidade, 7)

    def test_saida_maior_que_estoque_400(self):
        item = criar_item(quantidade=2)
        resp = self.movimentar(item, "saida", 5)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        item.refresh_from_db()
        self.assertEqual(item.quantidade, 2)
        self.assertFalse(MovimentacaoEstoque.objects.exists())

    def test_tipo_invalido_400(self):
        resp = self.movimentar(criar_item(), "roubo", 1)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("tipo", resp.data)

    def test_item_inexistente_400(self):
        resp = self.client.post(
            "/api/movimentacoes/",
            {"item": 9999, "tipo": "entrada", "quantidade": 1, "motivo": "x"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.data["item"][0], "Não existe item com id 9999.")

    def test_filtro_por_item_e_tipo(self):
        a = criar_item(codigo_barras="7891234567895")
        b = criar_item(codigo_barras="7891234567896")
        self.movimentar(a, "entrada", 1)
        self.movimentar(a, "saida", 1)
        self.movimentar(b, "entrada", 1)
        self.assertEqual(len(self.client.get(f"/api/movimentacoes/?item={a.id}").data), 2)
        resp = self.client.get(f"/api/movimentacoes/?item={a.id}&tipo=saida")
        self.assertEqual(len(resp.data), 1)

    def test_so_o_motivo_pode_ser_alterado(self):
        mov_id = self.movimentar(criar_item(), "entrada", 1).data["id"]
        resp = self.client.patch(
            f"/api/movimentacoes/{mov_id}/", {"motivo": "Nota 123"}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp = self.client.patch(
            f"/api/movimentacoes/{mov_id}/", {"quantidade": 50}, format="json"
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_apagar_item_com_historico_409(self):
        item = criar_item()
        self.movimentar(item, "entrada", 1)
        resp = self.client.delete(f"/api/itens/{item.id}/")
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Item.objects.filter(pk=item.id).exists())


class AdminMovimentacaoTests(TestCase):
    """Movimentações criadas pelo /admin/ também atualizam o estoque."""

    url = "/admin/itens/movimentacaoestoque/add/"

    def setUp(self):
        User.objects.create_superuser("admin", "admin@exemplo.com", "senha-teste")
        self.client.login(username="admin", password="senha-teste")

    def enviar(self, item, tipo, quantidade):
        return self.client.post(
            self.url,
            {"item": item.id, "tipo": tipo, "quantidade": quantidade, "motivo": "Admin"},
        )

    def test_entrada_pelo_admin_atualiza_estoque(self):
        item = criar_item(quantidade=4)
        resp = self.enviar(item, "entrada", 6)
        self.assertEqual(resp.status_code, 302)  # salvou e voltou para a lista
        item.refresh_from_db()
        self.assertEqual(item.quantidade, 10)

    def test_saida_maior_que_estoque_mostra_erro_no_admin(self):
        item = criar_item(quantidade=2)
        resp = self.enviar(item, "saida", 5)
        self.assertEqual(resp.status_code, 200)  # formulário de volta, com erro
        self.assertContains(resp, "Estoque insuficiente")
        item.refresh_from_db()
        self.assertEqual(item.quantidade, 2)
        self.assertFalse(MovimentacaoEstoque.objects.exists())

    def test_editar_no_admin_so_muda_o_motivo(self):
        item = criar_item(quantidade=4)
        self.enviar(item, "entrada", 6)
        mov = MovimentacaoEstoque.objects.get()
        resp = self.client.post(
            f"/admin/itens/movimentacaoestoque/{mov.id}/change/",
            {"item": item.id, "tipo": "saida", "quantidade": 99, "motivo": "Nota 77"},
        )
        self.assertEqual(resp.status_code, 302)
        mov.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual((mov.tipo, mov.quantidade, mov.motivo), ("entrada", 6, "Nota 77"))
        self.assertEqual(item.quantidade, 10)
