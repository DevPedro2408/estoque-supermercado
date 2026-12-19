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


