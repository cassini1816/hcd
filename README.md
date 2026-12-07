# Mapeamento de Assentamentos e Cadastro de Famílias — MVP

[![CI](https://github.com/cassini1816/hcd/actions/workflows/ci.yml/badge.svg)](https://github.com/cassini1816/hcd/actions/workflows/ci.yml)

Aplicação web para técnicos do Trabalho Social da Cohapar (Companhia de Habitação do Paraná). Ela permite **mapear assentamentos** irregulares e **cadastrar as famílias** que moram neles, **inclusive sem internet**, em campo. Os dados são enviados ao servidor quando a conexão volta.

> **Protótipo acadêmico.** Este é um MVP desenvolvido para uma disciplina, em parceria com a Cohapar. **Não é um sistema oficial.** Use apenas dados fictícios. Veja a seção [Privacidade](#privacidade-e-dados-pessoais).

## Funcionalidades

| Requisito | O que faz |
|---|---|
| RF01 – Cadastro de assentamentos | Nome, município, situação, descrição e localização. A localização pode vir do **GPS do aparelho**, de um toque no mapa ou das coordenadas digitadas. |
| RF02 – Consulta de assentamentos | Busca por nome ou município, mapa com todos os assentamentos, paginação de 20 e detalhe com as famílias do assentamento. |
| RF03 – Cadastro de famílias | Os mesmos campos do *Cadastro de Pretendentes* da Cohapar, em 4 etapas: responsável, cônjuge, composição familiar e condições de moradia. |
| RF04 – Consulta e atualização | Busca por código familiar, nome ou CPF do responsável, e edição completa sem perder o vínculo com o assentamento. |
| Offline | Os cadastros feitos sem conexão ficam no aparelho (IndexedDB) e são enviados automaticamente quando a conexão volta. A tela **Pendências** mostra o que ainda não foi enviado e o que precisa de correção. |

## Tecnologias

Python 3.12+ · Django 5.2 LTS · PostgreSQL · HTMX 2.0 · Leaflet 1.9.4 · HTML/CSS/JavaScript sem framework. O modo offline usa *service worker* e IndexedDB.

O Leaflet e o HTMX ficam em `static/vendor/` para funcionar sem internet. O mapa de fundo vem do OpenStreetMap. As áreas já vistas ficam guardadas no aparelho.

## Instalação (Windows ou Linux)

Pré-requisitos: Python 3.12 ou mais recente, PostgreSQL 14 ou mais recente e Git.

```bash
git clone https://github.com/cassini1816/hcd.git
cd hcd

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### Banco de dados

Crie o banco no PostgreSQL:

```sql
CREATE DATABASE cohapar_mvp;
```

Copie `.env.example` para `.env` e preencha os dados. Gere uma chave secreta com:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

> Para um teste rápido sem PostgreSQL, coloque `DB_ENGINE=sqlite` no `.env`.

### Executar

```bash
python manage.py migrate
python manage.py createcachetable     # tabela usada pelo limite de tentativas de login
python manage.py createsuperuser      # seu usuário de acesso
python manage.py popular_demo         # opcional: dados FICTÍCIOS para demonstração
python manage.py runserver
```

Acesse <http://localhost:8000> e entre com o usuário criado. Novos técnicos podem ser cadastrados em `/admin/`.

### Testes e cobertura

```bash
python manage.py test                         # roda todos os testes

pip install -r requirements-dev.txt           # uma vez: instala o coverage
coverage run manage.py test                   # roda os testes medindo a cobertura
coverage report                               # tabela por arquivo (linhas + ramificações)
coverage html                                 # relatório navegável em htmlcov/index.html
```

A configuração está em `.coveragerc`. No GitHub, o CI (`.github/workflows/ci.yml`) roda tudo isso a cada push e a cada pull request, com PostgreSQL e Python 3.12 e 3.13. Ele exige no mínimo 90% de cobertura e falha se houver migração faltando.

A configuração da cobertura está em `.coveragerc`. A medição inclui as ramificações (`branch = True`), ou seja, verifica se cada `if` foi exercitado nos dois sentidos. Ficam de fora as migrações geradas pelo Django e os próprios arquivos de teste.

Os testes são de dois tipos:
- **Unitários:** validadores de CPF, NIS e telefone, regra da renda, versionamento do modelo e limite de login.
- **De integração:** passam pelas URLs, views, formulários e banco. Cobrem cadastro, edição, sincronização offline, conflito de versão, CSRF e acesso sem login.

Os testes cobrem as validações, a unicidade do código familiar e do CPF do responsável, o vínculo com o assentamento, a atualização, a sincronização offline (idempotência, erros, CSRF, sessão) e o escape de conteúdo malicioso.

## Como usar o modo offline

1. **Com internet**, entre no sistema e abra as telas de cadastro uma vez. O aparelho guarda as telas para uso sem conexão.
2. Em campo, sem sinal, os cadastros são salvos no aparelho. A faixa no topo mostra **"📴 Sem conexão"**, e o menu **Pendências** mostra quantos cadastros ainda não foram enviados.
3. Uma família pode ser ligada a um assentamento que também foi criado offline. O envio respeita essa ordem.
4. Quando a conexão volta, o envio é automático. Se o servidor recusar algum dado (por exemplo, um código familiar repetido), o item fica em **Pendências** com a mensagem e o botão **Revisar e corrigir**.

**Requisitos do navegador:** o modo offline exige **HTTPS** ou `localhost`. Para testar no celular pela rede local (`http://192.168...`), use um túnel HTTPS ou publique com certificado. Sem HTTPS, o sistema funciona, mas só online.

⚠️ Enquanto houver pendências, não limpe os dados do navegador: os cadastros não enviados estão **somente** naquele aparelho.

## Estrutura

```
config/          configurações, páginas gerais, sincronização offline (views.py)
assentamentos/   modelo, formulário, telas e testes de assentamentos
familias/        Família + Pessoa, formulários, cadastro.py (validação conjunta), opções, testes
templates/       páginas (Django templates)
static/js/       offline.js (fila e envio), sw.js (service worker), cadastro.js (etapas), mapa.js
docs/            registro de decisões (mudanças de escopo em relação à especificação)
```

## Privacidade e dados pessoais

O cadastro segue o formulário da Cohapar e inclui **dados pessoais e dados sensíveis** (LGPD, art. 5º, II): raça/cor e deficiência, além de CPF, renda e benefícios sociais.

- O acesso exige login, e todas as páginas de dados são protegidas no servidor.
- Ao sair, as cópias de páginas guardadas no aparelho são apagadas.
- **Não use dados reais** neste protótipo. A política de acesso e a base legal precisam ser definidas com a Cohapar antes do uso real (ver [docs/decisoes.md](docs/decisoes.md)).
- Nunca envie o arquivo `.env` para o repositório.

## Produção (resumo)

`DJANGO_DEBUG=False`, uma `DJANGO_SECRET_KEY` forte, `DJANGO_ALLOWED_HOSTS` e `DJANGO_CSRF_TRUSTED_ORIGINS` preenchidos, HTTPS obrigatório e `python manage.py collectstatic`, com os arquivos estáticos servidos pelo servidor web. Ainda não há implantação definida (seção 16 da especificação).
