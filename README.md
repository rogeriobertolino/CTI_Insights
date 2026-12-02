# CTI Insights

![SENAI](https://img.shields.io/badge/SENAI-An%C3%A1lise%20e%20Desenvolvimento%20de%20Sistemas-blue?style=for-the-badge)
![Período](https://img.shields.io/badge/Per%C3%ADodo-2%C2%BA%20Semestre%2F2026-informational?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Em%20produ%C3%A7%C3%A3o-success?style=for-the-badge)

**Projeto Integrador** do curso de **Análise e Desenvolvimento de Sistemas (ADS)** do **SENAI**, 2º semestre de 2026, baseado na Situação de Aprendizagem proposta pela empresa **Provedor CTI**.

O CTI Insights é uma aplicação web para **validar e analisar as planilhas comerciais** da Provedor CTI. O usuário envia a planilha de clientes, vê os erros antes de qualquer envio e acompanha os indicadores da carteira em um dashboard. **Somente as linhas válidas são gravadas.**

## Em produção

| Serviço | Endereço | Hospedagem |
|---|---|---|
| Aplicação (front-end) | https://cti-insights-pink.vercel.app | Vercel |
| API (back-end Java) | https://cti-insights-api-h2md.onrender.com/api/health | Render (Docker) |
| Serviço de dados (Python) | https://cti-insights-etl-jkm2.onrender.com/saude | Render (Docker) |
| Documentação do Python | [/docs](https://cti-insights-etl-jkm2.onrender.com/docs) · [/redoc](https://cti-insights-etl-jkm2.onrender.com/redoc) | Render |
| Banco de dados | PostgreSQL gerenciado (Azure Database for PostgreSQL) | Azure |

> Os serviços do Render estão no plano gratuito e "dormem" quando ficam parados. O primeiro acesso pode levar até 1 minuto. O front já dispara um "acordar" na API quando a página abre.

## Unidades curriculares integradas

- **Frameworks Front-end:** interface Vue 3 e experiência de navegação.
- **Desenvolvimento Back-end:** API Spring Boot, segurança com JWT e regras de negócio.
- **Ciência de Dados:** ETL, limpeza dos dados, estatística e geração de insights em Python.
- **Computação em Nuvem:** deploy na Vercel, no Render e no Azure.
- **Automação Industrial** e **Relações Humanas e Cidadania:** documentadas em [`docs/`](docs/).

## Pastas e o papel de cada uma

| Pasta | Camada | O que faz | Documentação |
|---|---|---|---|
| `src/` (+ `index.html`, `vite.config.js`, `package.json` na raiz) | **Front-end** | Vue 3: login, leitura e validação do `.xlsx` no navegador, envio das linhas válidas, dashboards e gestão de contas | [frontend/README.md](frontend/README.md) |
| `backend/` | **Back-end** | Spring Boot: autenticação JWT, autorização por perfil, revalidação das linhas, criação do lote e chamada ao Python | [backend/README.md](backend/README.md) |
| `analytics-python/` | **Ciência de dados** | FastAPI + pandas: limpa, padroniza, calcula as estatísticas, escreve os insights e grava os dados analíticos | [analytics-python/README.md](analytics-python/README.md) |
| `database/` | Banco | `schema.sql` com todas as tabelas (PostgreSQL local, Neon ou Azure) | — |
| `deploy/`, `render.yaml`, `vercel.json` | Nuvem | Blueprint do Render, configuração da Vercel, migrações e Bicep do Azure | [deploy/azure/README.md](deploy/azure/README.md) |
| `sample-data/` | Testes | `dados.xlsx`: planilha de exemplo (38 linhas, 32 válidas) | — |
| `tests/`, `testes/` | Testes | Testes do front (`node --test`), do Python (`unittest`) e o teste integrado `testes/testar_tudo.py` | — |
| `docs/` | Documentação | Relatórios das demais disciplinas e guias complementares | — |
| `python/` | Legado | Script do fluxo antigo de importação (`POST /api/v1/imports`), mantido por compatibilidade | — |

> **Por que o front-end não está em `frontend/`?** O projeto Vue está na raiz do repositório porque a Vercel e o Vite foram configurados assim desde o início. A pasta `frontend/` contém apenas o README que documenta essa camada.

## Arquitetura

```mermaid
flowchart LR
    U(("Usuário")) --> F["Front-end<br/>Vue 3 · Vercel"]
    F -->|"HTTPS + JSON<br/>Authorization: Bearer JWT"| J["Back-end<br/>Spring Boot · Render"]
    J -->|"POST /etl<br/>X-ETL-Key"| P["Ciência de dados<br/>FastAPI · Render"]
    J <-->|"JDBC (Spring Data JPA)<br/>usuarios, upload_lote, telemetria<br/>lê estatistica_lote"| DB[("PostgreSQL<br/>Azure · Neon · local")]
    P <-->|"SQLAlchemy + psycopg<br/>cliente, contrato, consultor,<br/>segmento, servico, estatistica_lote"| DB
```

Regras de comunicação:

- **O front-end nunca acessa o banco.** Ele só conversa com a API Java, por HTTP.
- **O Java não faz a análise.** Ele autentica, valida de novo e encaminha as linhas válidas ao Python.
- **O Python não é chamado pelo navegador.** Só o Java chama `POST /etl`, com a chave `X-ETL-Key`.
- **Cada um grava o que é seu:** o Java grava usuários, lotes e auditoria. O Python grava os dados analíticos e o JSON de estatísticas que o dashboard lê.

### O caminho de uma planilha

```mermaid
sequenceDiagram
    actor U as Usuário
    participant F as Vue (navegador)
    participant J as Spring Boot
    participant P as FastAPI (Python)
    participant DB as PostgreSQL
    U->>F: escolhe o .xlsx
    F->>F: lê e valida no navegador (Pinia)
    U->>F: confirma o envio
    F->>J: POST /api/uploads/validadas (só as linhas válidas)
    J->>J: revalida cada linha (Bean Validation + regras)
    J->>DB: grava upload_lote = PENDENTE
    J->>P: GET /saude, depois POST /etl + X-ETL-Key
    P->>DB: lote PROCESSANDO → limpa, calcula, grava → PROCESSADO
    J-->>F: 201 {lote, rejeitadas}
    F->>J: GET /api/dashboard?loteId=N
    J->>DB: lê estatistica_lote
    J-->>F: JSON dos gráficos
```

Se o Python estiver desligado ou falhar, o Java marca o lote como **ERRO** com o motivo, e o dashboard mostra essa mensagem.

## Banco de dados

```mermaid
erDiagram
    USUARIOS {
        bigint id PK
        varchar email UK
        varchar senha_hash "BCrypt"
        varchar perfil "USER ou ADMIN"
        varchar status_cadastro "PENDENTE, APROVADO, RECUSADO, BLOQUEADO"
    }
    UPLOAD_LOTE {
        bigint id PK
        varchar arquivo_nome
        varchar status "PENDENTE, PROCESSANDO, PROCESSADO, ERRO"
        int total_linhas
        int linhas_validas
        int linhas_invalidas
        int linhas_rejeitadas_etl
        varchar mensagem
    }
    CONSULTOR {
        bigint id_consultor PK
        varchar nome
        varchar email UK
    }
    CLIENTE {
        bigint id_cliente PK
        varchar codigo_cti UK
        bigint id_consultor FK
        varchar segmento
        char nivel "A, B ou C"
        numeric faturamento_anual
        bigint lote_id
    }
    SERVICO {
        bigint id_servico PK
        varchar nome
    }
    CONTRATO {
        bigint id_contrato PK
        bigint id_cliente FK
        bigint id_servico FK
        date data_inicio
        numeric valor
        varchar status
        bigint lote_id
    }
    SEGMENTO {
        bigint id PK
        varchar nome UK
    }
    ESTATISTICA_LOTE {
        bigint id PK
        bigint lote_id FK
        text resultado "JSON do dashboard"
    }
    CONSULTOR ||--o{ CLIENTE : atende
    CLIENTE ||--o{ CONTRATO : possui
    SERVICO ||--o{ CONTRATO : compoe
    UPLOAD_LOTE ||--o| ESTATISTICA_LOTE : gera
```

| Tabela | Quem grava |
|---|---|
| `usuarios`, `telemetria` | Back-end Java |
| `upload_lote` | Java cria (`PENDENTE`) e marca `ERRO`; o Python muda para `PROCESSANDO` e `PROCESSADO` |
| `cliente`, `consultor`, `servico`, `contrato`, `segmento`, `estatistica_lote` | Python, a cada planilha processada. As telas de gestão comercial (admin) também editam `cliente`, `consultor`, `servico` e `contrato` pelo Java |

O script completo está em [`database/schema.sql`](database/schema.sql) e pode ser executado mais de uma vez, porque usa `IF NOT EXISTS`.

## Tecnologias

| Camada | Tecnologias |
|---|---|
| Front-end | Vue 3 (Composition API), Vite 8, Pinia, Vue Router 4, Axios, Tailwind CSS 4, Chart.js 4, SheetJS |
| Back-end | Java 25, Spring Boot 3.5, Spring Web, Spring Security, Spring Data JPA/Hibernate, Bean Validation, JJWT 0.12, driver JDBC do PostgreSQL |
| Ciência de dados | Python 3.12, FastAPI, Uvicorn, Pydantic, pandas, NumPy, SciPy, SQLAlchemy 2, psycopg 3, python-dotenv |
| Banco | PostgreSQL (Azure em produção; Neon ou local também funcionam) |
| Nuvem | Vercel (front), Render com Docker (Java e Python), Azure (banco) |

> O enunciado cita Java 21. Este projeto usa **Java 25** (`pom.xml` e `backend/Dockerfile`), que mantém compatibilidade com o código escrito para o 21.

## Como rodar localmente

**Pré-requisitos:** Node.js 22+, Java 25 (JDK), Python 3.12+ e um PostgreSQL (local ou Neon). O Maven não precisa ser instalado: o projeto tem o Maven Wrapper (`mvnw`).

A ordem importa: **1) banco e Python → 2) back-end → 3) front-end.** O Java pergunta ao Python se ele está ligado antes de enviar cada lote, e o front precisa da API para login e envio.

### 1. Banco e Python (porta 8000)

```powershell
# Crie as tabelas uma vez (troque usuário e banco pelos seus)
psql -U cti -d cti_insights -f database/schema.sql

cd analytics-python
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env              # preencha DB_HOST, DB_NAME, DB_USER, DB_PASSWORD, DB_SSLMODE, ETL_API_KEY
python testar_conexao.py            # deve mostrar "Conectou!"
uvicorn api:app --port 8000         # http://localhost:8000/saude e /docs
```

### 2. Back-end (porta 8080), em outro terminal

```powershell
cd backend
$env:DATABASE_URL = 'jdbc:postgresql://localhost:5432/cti_insights'
$env:DATABASE_USER = 'cti'
$env:DATABASE_PASSWORD = '...'
$env:JWT_SECRET_BASE64 = '...'               # 32 bytes aleatórios em Base64 (veja backend/README.md)
$env:ETL_API_KEY = 'a-mesma-chave-do-python'
.\mvnw.cmd spring-boot:run                   # Linux/macOS: ./mvnw spring-boot:run
```

Confira com `curl http://localhost:8080/api/health`, que deve responder `{"status":"ok"}`.

### 3. Front-end (porta 5173), em outro terminal, na raiz

```powershell
npm install
npm run dev
```

Acesse http://localhost:5173. O Vite encaminha `/api` para `http://127.0.0.1:8080`.

### Primeiro acesso

Cadastre-se pela tela **Cadastrar**. Por padrão a conta nasce **PENDENTE** e precisa de um administrador. Para criar o primeiro administrador, rode no banco:

```sql
UPDATE usuarios SET perfil = 'ADMIN', status_cadastro = 'APROVADO' WHERE email = 'seu-email@exemplo.com';
```

Em testes locais, também é possível subir o back-end com `CADASTRO_REQUER_APROVACAO=false`, para liberar o login logo após o cadastro.

### Outras formas de rodar

- **Docker Compose:** `docker compose up --build` sobe PostgreSQL, API, Python e Nginx (preencha `JWT_SECRET_BASE64` e `ETL_API_KEY` no `.env` da raiz).
- **Atalho no Windows:** `npm start` sobe banco, Python e back-end pelos scripts de `scripts/`, e `npm run status` mostra a situação. Esse atalho depende de uma configuração local em `%LOCALAPPDATA%\CTI_Insights`.

### Variáveis de ambiente

| Serviço | Variáveis principais |
|---|---|
| Front-end | `VITE_BACKEND_ORIGIN` (produção: origem HTTPS da API, sem `/api`); `API_PROXY_TARGET` (desenvolvimento, padrão `http://127.0.0.1:8080`) |
| Back-end | `DATABASE_URL`, `DATABASE_USER`, `DATABASE_PASSWORD`, `JWT_SECRET_BASE64`, `CORS_ORIGIN`, `ETL_URL`, `ETL_API_KEY`, `CADASTRO_REQUER_APROVACAO` |
| Python | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`, `ETL_API_KEY` |

`ETL_API_KEY` precisa ter **o mesmo valor** no Java e no Python. Os arquivos `.env.example` de cada pasta mostram o formato. Nenhum `.env` real vai para o Git.

## Testes

```powershell
npm test                                                     # front-end (node --test)
.\backend\mvnw.cmd -f backend/pom.xml test                   # back-end (JUnit + H2)
python -m unittest discover -s tests/analytics               # ciência de dados
python testes/testar_tudo.py                                 # teste integrado (sem login)
```

Teste de ponta a ponta com `sample-data/dados.xlsx`: **38 linhas, 32 válidas, 6 com erro, 61 contratos e faturamento médio de R$ 2.261.250,00.**

## Documentação de cada camada

- [Front-end](frontend/README.md)
- [Back-end](backend/README.md)
- [Ciência de dados](analytics-python/README.md)
- [Deploy no Azure](deploy/azure/README.md)
