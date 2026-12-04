# API de Controle de Estoque de Mercado

**Grupo:** XX  |  **Tema:** XX — Mercado (controle de estoque e validade)

**Integrantes:**

- Nome do integrante 1 (Líder / Integrador)
- Nome do integrante 2
- Nome do integrante 3
- Nome do integrante 4
- Nome do integrante 5

## Descrição do problema

Um mercado precisa saber **o que está acabando** e **o que está vencendo**.
Esta API (Django + Django REST Framework) cadastra os itens com preço, estoque e
validade, permite filtrar os que estão com estoque baixo, repor o estoque quando
chega mercadoria e consultar um resumo com os números gerais do mercado.

## Como instalar e rodar

```bash
git clone <link-do-repositorio>
cd <pasta-do-repositorio>

python -m venv venv
venv\Scripts\activate            # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser   # para acessar o /admin/ (não coloque a senha no README)
python manage.py runserver
```

- API: <http://127.0.0.1:8000/api/itens/>
- Admin: <http://127.0.0.1:8000/admin/>
- Testes automáticos: `python manage.py test`

## Estrutura

```
config/     configurações do projeto (settings, urls)
itens/      app do recurso principal
  models.py       model Item
  serializers.py  ItemSerializer (validações) e ReporEstoqueSerializer
  views.py        ItemViewSet (ModelViewSet), ação repor e rota resumo (@api_view)
  urls.py         router + rota resumo
  admin.py        ItemAdmin
  tests.py        testes automáticos
```

## Model `Item`

| Campo | Tipo | Regra |
|---|---|---|
| `id` | automático | somente leitura |
| `nome` | CharField(100) | |
| `codigo_barras` | CharField(13) | único, exatamente 13 dígitos |
| `categoria` | CharField(50) | |
| `preco` | DecimalField | maior que zero |
| `quantidade` | PositiveIntegerField | padrão 0 |
| `validade` | DateField | não pode estar no passado ao cadastrar |
| `ativo` | BooleanField | padrão `true` |
| `criado_em` | DateTimeField (`auto_now_add`) | somente leitura |

## Endpoints

| Verbo | Rota | Descrição | Sucesso |
|---|---|---|---|
| GET | `/api/itens/` | Lista os itens (aceita filtros) | 200 |
| POST | `/api/itens/` | Cria um item | 201 |
| GET | `/api/itens/{id}/` | Detalha um item | 200 |
| PUT | `/api/itens/{id}/` | Substitui o item inteiro | 200 |
| PATCH | `/api/itens/{id}/` | Altera campos do item | 200 |
| DELETE | `/api/itens/{id}/` | Remove o item | 204 |
| POST | `/api/itens/{id}/repor/` | Soma uma quantidade positiva ao estoque | 200 |
| GET | `/api/itens/resumo/` | Resumo: estoque baixo, vencidos e valor do estoque | 200 |

**Filtros da listagem** (podem ser combinados):

- `?categoria=Bebidas` — itens da categoria (sem diferenciar maiúsculas)
- `?estoque_baixo=true` — itens com `quantidade` menor que 10
- `?search=arroz` — busca por nome ou código de barras
- `?ordering=preco` ou `?ordering=-preco` — ordenação

**Erros:** `400` dados inválidos · `404` id inexistente · `405` verbo não permitido.

## Exemplos de requisição e resposta

### GET `/api/itens/`

```json
[
  {
    "id": 1,
    "nome": "Arroz 5kg",
    "codigo_barras": "7891234567895",
    "categoria": "Mercearia",
    "preco": "29.90",
    "quantidade": 5,
    "validade": "2027-06-01",
    "ativo": true,
    "criado_em": "2026-12-03T21:30:00.123456-03:00"
  }
]
```

### POST `/api/itens/` → 201

Requisição:

```json
{
  "nome": "Feijão 1kg",
  "codigo_barras": "7891234567899",
  "categoria": "Mercearia",
  "preco": "8.50",
  "quantidade": 20,
  "validade": "2027-08-10"
}
```

Resposta:

```json
{
  "id": 2,
  "nome": "Feijão 1kg",
  "codigo_barras": "7891234567899",
  "categoria": "Mercearia",
  "preco": "8.50",
  "quantidade": 20,
  "validade": "2027-08-10",
  "ativo": true,
  "criado_em": "2026-12-03T21:35:10.456789-03:00"
}
```

Erro (400), com código de barras inválido:

```json
{ "codigo_barras": ["O código de barras deve ter exatamente 13 dígitos numéricos."] }
```

### GET `/api/itens/2/` → 200

```json
{
  "id": 2,
  "nome": "Feijão 1kg",
  "codigo_barras": "7891234567899",
  "categoria": "Mercearia",
  "preco": "8.50",
  "quantidade": 20,
  "validade": "2027-08-10",
  "ativo": true,
  "criado_em": "2026-12-03T21:35:10.456789-03:00"
}
```

### PUT `/api/itens/2/` → 200 (todos os campos)

Requisição:

```json
{
  "nome": "Feijão Carioca 1kg",
  "codigo_barras": "7891234567899",
  "categoria": "Mercearia",
  "preco": "9.20",
  "quantidade": 20,
  "validade": "2027-08-10"
}
```

Resposta: o item completo, com `"nome": "Feijão Carioca 1kg"` e `"preco": "9.20"`.

### PATCH `/api/itens/2/` → 200 (só o que mudou)

Requisição:

```json
{ "preco": "9.50" }
```

Resposta: o item completo, com `"preco": "9.50"`.

### DELETE `/api/itens/2/` → 204

Sem corpo na resposta. Depois disso, `GET /api/itens/2/` devolve 404:

```json
{ "detail": "Não encontrado." }
```

### POST `/api/itens/1/repor/` → 200

Requisição:

```json
{ "quantidade": 20 }
```

Resposta: o item completo, com `"quantidade": 25` (era 5).

Erro (400), com `{ "quantidade": 0 }`:

```json
{ "quantidade": ["A quantidade a repor deve ser um número positivo."] }
```

### GET `/api/itens/resumo/` → 200

```json
{
  "total_itens": 3,
  "estoque_baixo": 2,
  "vencidos": 0,
  "vencendo_em_30_dias": 1,
  "valor_total_estoque": "781.50"
}
```

## Testes de requisição

Prints das requisições no navegador (tela do DRF) ou coleção exportada:
ver a pasta `docs/` do repositório.

Teste no navegador em `http://127.0.0.1:8000/api/itens/` (interface do DRF).

#Lista de Integrantes
1-Jean
2-Brenno
3-Jorge
4-Pedro
5-Layanne

