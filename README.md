# API de Controle de Estoque de Mercado

## Contexto: o problema que a API resolve

Um mercado precisa saber **o que está acabando** e **o que está vencendo**.
Esta API (Django + Django REST Framework) cadastra os itens do mercado com
estoque, preço e validade, e permite consultar rapidamente os produtos com
estoque baixo e repor o estoque quando chega mercadoria.

## Recurso principal

- **App:** `itens`
- **Rota:** `/api/itens/`
- **Campos:**

| Campo           | Tipo                | Observação                |
|-----------------|---------------------|---------------------------|
| `nome`          | texto (100)         |                           |
| `codigo_barras` | texto (13)          | único, 13 dígitos         |
| `categoria`     | texto (50)          |                           |
| `preco`         | decimal (10,2)      | maior que zero            |
| `quantidade`    | inteiro positivo    | padrão 0                  |
| `validade`      | data (AAAA-MM-DD)   | não pode estar no passado |

Rotas geradas pelo router: `GET/POST /api/itens/` e
`GET/PUT/PATCH/DELETE /api/itens/{id}/`.

## Validações (no serializer)

1. **`codigo_barras`**: exatamente 13 dígitos numéricos (`validate_codigo_barras`)
   e **único** (`unique=True` no model, validado automaticamente pelo DRF).
2. **`validade`**: não pode estar no passado **ao cadastrar**
   (`validate_validade`, só aplicada quando `self.instance is None`).
3. *(extra)* **`preco`**: deve ser maior que zero.

## Filtro (query string na listagem)

- `GET /api/itens/?categoria=Bebidas` → itens da categoria (sem diferenciar maiúsculas).
- `GET /api/itens/?estoque_baixo=true` → itens com `quantidade < 10`.
- Os dois podem ser combinados: `?categoria=Bebidas&estoque_baixo=true`.

## Ação extra (`@action`)

`POST /api/itens/{id}/repor/`

```json
{ "quantidade": 20 }
```

Regra de negócio: recebe uma quantidade **positiva** e **soma** ao estoque atual.
Retorna o item atualizado (200). Quantidade `0` ou negativa → 400; id inexistente → 404.

## Prévia da Entrega 2

- **Fornecedor** — quem fornece os itens (relação 1 fornecedor → N itens).
- **Categoria** — vira uma entidade própria (hoje é só um texto em `Item`),
  evitando nomes repetidos/digitados diferente.
- **MovimentacaoEstoque** — histórico de entradas e saídas de cada item
  (a ação `repor` passará a registrar uma movimentação).

---

## Como rodar

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install django djangorestframework

django-admin startproject mercado .
python manage.py startapp itens
```

1. Copie `models.py`, `serializers.py`, `views.py`, `urls.py` e `tests.py`
   para a pasta `itens/` (substituindo os arquivos gerados).
2. Em `mercado/settings.py`, adicione em `INSTALLED_APPS`:

```python
"rest_framework",
"itens",
```

3. Em `mercado/urls.py`:

```python
from django.urls import include, path

urlpatterns = [
    path("api/", include("itens.urls")),
]
```

4. Migre e execute:

```bash
python manage.py makemigrations itens
python manage.py migrate
python manage.py test itens        # roda os testes
python manage.py runserver
```

Teste no navegador em `http://127.0.0.1:8000/api/itens/` (interface do DRF).

#Lista de Integrantes
1-Jean
2-Brenno
3-Jorge
4-Pedro
5-Layanne
