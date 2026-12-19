# API de Controle de Estoque de Mercado

**Grupo:** 15  |  **Estoque de Supermercado:** — Mercado (controle de estoque e validade)

**Integrantes:**

- BRENNO (Líder / Integrador)
- JEAN
- LAYANNE
- PEDRO
- JORGE


## Descrição do problema

Um mercado precisa saber **o que está acabando** e **o que está vencendo**.
Esta API (Django + Django REST Framework) cadastra os itens com preço, estoque e
validade, permite filtrar os que estão com estoque baixo, repor o estoque quando
chega mercadoria e consultar um resumo com os números gerais do mercado.

**Entrega 2:** o mercado passa a organizar os itens por **categoria** (seção do
mercado) e **fornecedor**, e guarda o **histórico de entradas, saídas e ajustes**
de estoque. O banco de dados agora é **MySQL 8.0**, rodando no Docker.

## Como instalar e rodar

Pré-requisitos: Python 3.12+ e Docker Desktop.

```bash
git clone <link-do-repositorio>
cd <pasta-do-repositorio>

# 1. variáveis de ambiente: copie o exemplo e troque as senhas
copy .env.example .env           # Linux/Mac: cp .env.example .env

# 2. banco MySQL no Docker
docker compose up -d
docker compose ps                # espere o serviço "db" ficar (healthy)

# 3. ambiente Python
python -m venv venv
venv\Scripts\activate            # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt

# 4. tabelas e usuário do admin
python manage.py migrate
python manage.py createsuperuser   # para acessar o /admin/ (não coloque a senha no README)
python manage.py runserver
```

- API: <http://127.0.0.1:8000/api/>
- Admin: <http://127.0.0.1:8000/admin/>
- Testes automáticos: `python manage.py test`
- Conferir se falta migration: `python manage.py makemigrations --check`

> **Linux:** para instalar o `mysqlclient` é preciso antes
> `sudo apt install default-libmysqlclient-dev pkg-config build-essential`.
> No Windows o `pip` já baixa o pacote pronto.

> **Por que Django 5.2?** O Django 6.x só aceita MySQL 8.4 ou mais novo. Como a
> entrega pede `mysql:8.0`, o projeto usa o **Django 5.2 LTS** (versão de suporte
> longo), que é compatível com MySQL 8.0.

## Banco de dados (Docker + MySQL)

O arquivo `docker-compose.yml` (feito a partir do modelo da aula) sobe o
serviço `db` com a imagem `mysql:8.0`, no container `mysql-estoque`:

- **volume nomeado** `mysql_data`: os dados continuam lá depois de `docker compose down`;
- **healthcheck** com `mysqladmin ping`: o serviço só fica `healthy` quando o banco aceita conexões;
- **utf8mb4** (`--character-set-server=utf8mb4`), que aceita acentos e emojis;
- a pasta `docker/init` é montada em `/docker-entrypoint-initdb.d`. O script
  `01-permissoes-teste.sh` roda na primeira subida e dá ao usuário da aplicação
  permissão no banco `test_estoque_db`, usado pelo `python manage.py test`.

Um único arquivo `.env` serve ao Docker Compose e ao Django. Ele **não vai para
o Git** (está no `.gitignore`). O `.env.example` mostra as variáveis sem senhas reais:

| Variável | Quem usa |
|---|---|
| `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_PORT` | Docker Compose (cria o banco e o usuário) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Django (`settings.py`), com os mesmos valores |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` | Django (chave secreta fora do código) |

No `config/settings.py`, o `DATABASES` usa `django.db.backends.mysql`, lê os
dados `DB_*` com `python-dotenv` e define `charset` `utf8mb4`.

Comandos úteis:

```bash
docker compose up -d        # sobe o banco
docker compose ps           # mostra o status (healthy)
docker compose down         # para (os dados ficam no volume)
docker compose down -v      # para E APAGA os dados
```

### Conexão no DBeaver

Nova conexão → MySQL → Host `localhost`, Porta `3306`, Banco `estoque_db`, usuário
`estoque_user` e a senha do `.env`. Se aparecer "Public Key Retrieval is not allowed", em
*Driver properties* coloque `allowPublicKeyRetrieval = true`.

![Conexão no DBeaver](docs/dbeaver-conexao.png)

## Estrutura

```
config/     configurações do projeto (settings, urls)
docker/init/ script de inicialização do MySQL
itens/      app do recurso principal
  models.py       Categoria, Fornecedor, Item e MovimentacaoEstoque
  serializers.py  serializers com validações
  views.py        ViewSets, ação repor e rota resumo (@api_view)
  exceptions.py   transforma "registro em uso" (PROTECT) em erro 409
  urls.py         router + rota resumo
  admin.py        admin das 4 entidades
  tests.py        testes automáticos
  migrations/     0001 (Entrega 1) e 0002 (Entrega 2)
docker-compose.yml
.env.example
```

## Modelagem

```
Categoria 1 ───< N Item N >─── 1 Fornecedor
                   1
                   │
                   N
          MovimentacaoEstoque
```

Todas as ligações são N:1 com `ForeignKey` e `on_delete=PROTECT`:

| Ligação | `related_name` | Por que `PROTECT` |
|---|---|---|
| `Item.categoria → Categoria` | `categoria.itens` | não deixa uma seção com produtos ficar "órfã" |
| `Item.fornecedor → Fornecedor` | `fornecedor.itens` | não se perde quem entrega o produto |
| `MovimentacaoEstoque.item → Item` | `item.movimentacoes` | o histórico de estoque não pode sumir; para tirar um item de linha use `ativo=false` |

### `Categoria` (seção do mercado)

| Campo | Tipo | Regra |
|---|---|---|
| `id` | automático | somente leitura |
| `nome` | CharField(60) | **único** |
| `descricao` | TextField | opcional |
| `corredor` | CharField(10) | |
| `ativa` | BooleanField | padrão `true`; não dá para colocar item novo numa categoria inativa |

### `Fornecedor` (empresa que entrega os produtos)

| Campo | Tipo | Regra |
|---|---|---|
| `id` | automático | somente leitura |
| `razao_social` | CharField(150) | |
| `cnpj` | CharField(14) | **único**, exatamente 14 dígitos |
| `telefone` | CharField(15) | |
| `prazo_entrega_dias` | PositiveIntegerField | não aceita negativo |

### `Item` (recurso principal)

| Campo | Tipo | Regra |
|---|---|---|
| `id` | automático | somente leitura |
| `nome` | CharField(100) | |
| `codigo_barras` | CharField(13) | **único**, exatamente 13 dígitos |
| `categoria` | ForeignKey → Categoria (PROTECT) | id; inexistente → 400 |
| `fornecedor` | ForeignKey → Fornecedor (PROTECT) | id; inexistente → 400 |
| `categoria_nome`, `fornecedor_nome` | — | somente leitura, para facilitar a leitura |
| `preco` | DecimalField | maior que zero |
| `quantidade` | PositiveIntegerField | padrão 0 |
| `validade` | DateField | não pode estar no passado ao cadastrar |
| `ativo` | BooleanField | padrão `true` |
| `criado_em` | DateTimeField (`auto_now_add`) | somente leitura |

### `MovimentacaoEstoque` (histórico)

| Campo | Tipo | Regra |
|---|---|---|
| `id` | automático | somente leitura |
| `item` | ForeignKey → Item (PROTECT) | id; inexistente → 400 |
| `tipo` | choices: `entrada`, `saida`, `ajuste` | |
| `quantidade` | PositiveIntegerField | entrada/saída: maior que zero |
| `data_hora` | DateTimeField (`auto_now_add`) | somente leitura |
| `motivo` | CharField(150) | |
| `estoque_atual` | — | somente leitura: estoque do item depois da movimentação |

**Regra de negócio:** criar uma movimentação atualiza o estoque do item.
`entrada` soma, `saida` subtrai (se não houver estoque suficiente → 400) e
`ajuste` define a quantidade contada no inventário. Depois de registrada, só o
`motivo` pode ser alterado. A ação `/repor/` também registra uma `entrada`.
A regra fica no model (`MovimentacaoEstoque.registrar()`), então vale igual para a
API e para o `/admin/`: lá, estoque insuficiente aparece como erro no formulário.

## Endpoints

| Verbo | Rota | Descrição | Sucesso |
|---|---|---|---|
| GET | `/api/itens/` | Lista os itens (aceita filtros) | 200 |
| POST | `/api/itens/` | Cria um item | 201 |
| GET | `/api/itens/{id}/` | Detalha um item | 200 |
| PUT | `/api/itens/{id}/` | Substitui o item inteiro | 200 |
| PATCH | `/api/itens/{id}/` | Altera campos do item | 200 |
| DELETE | `/api/itens/{id}/` | Remove o item (409 se tiver movimentações) | 204 |
| POST | `/api/itens/{id}/repor/` | Soma uma quantidade positiva ao estoque | 200 |
| GET | `/api/itens/resumo/` | Resumo: estoque baixo, vencidos e valor do estoque | 200 |
| GET, POST | `/api/categorias/` | Lista / cria categorias | 200 / 201 |
| GET, PUT, PATCH, DELETE | `/api/categorias/{id}/` | Detalha / altera / remove (409 se tiver itens) | 200 / 204 |
| GET, POST | `/api/fornecedores/` | Lista / cria fornecedores | 200 / 201 |
| GET, PUT, PATCH, DELETE | `/api/fornecedores/{id}/` | Detalha / altera / remove (409 se tiver itens) | 200 / 204 |
| GET, POST | `/api/movimentacoes/` | Lista o histórico / registra movimentação | 200 / 201 |
| GET, PUT, PATCH, DELETE | `/api/movimentacoes/{id}/` | Detalha / altera o motivo / remove | 200 / 204 |

**Filtros da listagem de itens** (podem ser combinados):

- `?categoria=1` — itens da categoria de id 1 (também aceita o nome: `?categoria=Bebidas`)
- `?fornecedor=2` — itens do fornecedor de id 2
- `?estoque_baixo=true` — itens com `quantidade` menor que 10
- `?search=arroz` — busca por nome ou código de barras
- `?ordering=preco` ou `?ordering=-preco` — ordenação

**Outros filtros:** `/api/categorias/?ativa=true`, `/api/categorias/?search=bebidas`,
`/api/fornecedores/?search=alfa`, `/api/movimentacoes/?item=1&tipo=saida`.

**Erros:** `400` dados inválidos (inclusive id de categoria/fornecedor/item
inexistente) · `404` id inexistente na URL · `405` verbo não permitido ·
`409` apagar registro em uso.

## Exemplos de requisição e resposta

### POST `/api/categorias/` → 201

```json
{ "nome": "Mercearia", "descricao": "Grãos e enlatados", "corredor": "A1" }
```

Resposta:

```json
{ "id": 1, "nome": "Mercearia", "descricao": "Grãos e enlatados", "corredor": "A1", "ativa": true }
```

### POST `/api/fornecedores/` → 201

```json
{
  "razao_social": "Distribuidora Alfa LTDA",
  "cnpj": "12345678000190",
  "telefone": "11999990000",
  "prazo_entrega_dias": 3
}
```

Resposta: o mesmo objeto com `"id": 1`.

### POST `/api/itens/` → 201

Requisição (categoria e fornecedor vão pelo **id**):

```json
{
  "nome": "Feijão 1kg",
  "codigo_barras": "7891234567899",
  "categoria": 1,
  "fornecedor": 1,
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
  "categoria": 1,
  "categoria_nome": "Mercearia",
  "fornecedor": 1,
  "fornecedor_nome": "Distribuidora Alfa LTDA",
  "preco": "8.50",
  "quantidade": 20,
  "validade": "2027-08-10",
  "ativo": true,
  "criado_em": "2026-12-18T21:35:10.456789-03:00"
}
```

Erro (400), com categoria inexistente:

```json
{ "categoria": ["Não existe categoria com id 99."] }
```

Erro (400), com código de barras inválido:

```json
{ "codigo_barras": ["O código de barras deve ter exatamente 13 dígitos numéricos."] }
```

### GET `/api/itens/?categoria=1` → 200

Lista só os itens da categoria 1, no mesmo formato acima.

### GET `/api/itens/2/` → 200

O item completo (mesmo formato da resposta do POST).

### PUT `/api/itens/2/` → 200 (todos os campos)

```json
{
  "nome": "Feijão Carioca 1kg",
  "codigo_barras": "7891234567899",
  "categoria": 1,
  "fornecedor": 1,
  "preco": "9.20",
  "quantidade": 20,
  "validade": "2027-08-10"
}
```

Resposta: o item completo, com `"nome": "Feijão Carioca 1kg"` e `"preco": "9.20"`.

### PATCH `/api/itens/2/` → 200 (só o que mudou)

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

```json
{ "quantidade": 20 }
```

Resposta: o item completo, com `"quantidade": 25` (era 5). A reposição aparece
em `/api/movimentacoes/` como uma `entrada`.

Erro (400), com `{ "quantidade": 0 }`:

```json
{ "quantidade": ["A quantidade a repor deve ser um número positivo."] }
```

### POST `/api/movimentacoes/` → 201

```json
{ "item": 1, "tipo": "saida", "quantidade": 3, "motivo": "Venda no caixa 2" }
```

Resposta:

```json
{
  "id": 4,
  "item": 1,
  "item_nome": "Arroz 5kg",
  "tipo": "saida",
  "quantidade": 3,
  "motivo": "Venda no caixa 2",
  "data_hora": "2026-12-18T21:40:00.000000-03:00",
  "estoque_atual": 22
}
```

Erro (400), saída maior que o estoque:

```json
{ "quantidade": ["Estoque insuficiente: o item tem 22 unidade(s)."] }
```

### DELETE `/api/categorias/1/` → 409 (categoria em uso)

```json
{ "detail": "Não é possível excluir: este registro está em uso por 2 itens. Remova ou altere esses registros antes." }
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

Teste no navegador em `http://127.0.0.1:8000/api/` (interface do DRF).
