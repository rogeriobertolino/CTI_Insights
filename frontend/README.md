# CTI Insights · Front-end

Interface web do CTI Insights em **Vue 3**. O usuário entra no sistema, envia a planilha de clientes, **vê os erros antes de qualquer gravação**, libera só as linhas válidas e acompanha os indicadores da carteira em um dashboard.

**Aplicação em produção:** https://cti-insights-pink.vercel.app

> **Onde está o código?** O projeto Vue fica na **raiz do repositório** (`src/`, `index.html`, `vite.config.js`, `package.json`), porque a Vercel e o Vite foram configurados assim desde o início. Esta pasta `frontend/` contém só esta documentação. Todos os caminhos abaixo são relativos à raiz.

## Sumário

1. [Tecnologias](#tecnologias)
2. [O que esta camada faz](#o-que-esta-camada-faz)
3. [Validar no front não substitui o servidor](#validar-no-front-não-substitui-o-servidor)
4. [Arquitetura: View → Store → Service → API](#arquitetura-view--store--service--api)
5. [Estrutura de `src/`](#estrutura-de-src)
6. [Mapa de arquivos por domínio](#mapa-de-arquivos-por-domínio)
7. [Pinia](#pinia)
8. [Axios](#axios)
9. [Vue Router](#vue-router)
10. [Validação da planilha](#validação-da-planilha)
11. [Configurar, rodar e publicar](#configurar-rodar-e-publicar)

## Tecnologias

| Pacote | Versão | Uso |
|---|---|---|
| [Vue 3](https://vuejs.org) | 3.5 | Framework da interface. As telas usam **Composition API** com `<script setup>` |
| [Vite](https://vite.dev) | 8 | Servidor de desenvolvimento (com proxy para a API) e build |
| [Pinia](https://pinia.vuejs.org) | 4 | Estado centralizado: sessão, planilha e cadastros |
| [Vue Router](https://router.vuejs.org) | 4 | Navegação entre telas e guarda de acesso por perfil |
| [Axios](https://axios-http.com) | 1 | Chamadas HTTP à API, com interceptadores do token |
| [Tailwind CSS](https://tailwindcss.com) | 4 | Estilização, via plugin `@tailwindcss/vite` |
| [Chart.js](https://www.chartjs.org) | 4 | Gráficos do dashboard (barra, linha e rosca) |
| [SheetJS (`xlsx`)](https://docs.sheetjs.com) | 0.20.3 | Leitura de `.xlsx`, `.xls` e `.csv` no navegador |

O SheetJS vem do CDN oficial (fixado em `package.json`), porque o pacote `xlsx` do npm público parou na versão antiga 0.18.5.

## O que esta camada faz

| Função | Telas | Como |
|---|---|---|
| **Login e cadastro** | `LoginView`, `RegisterView`, `RecuperarSenhaView`, `RedefinirSenhaView`, `AlterarSenhaView` | Envia e-mail e senha para a API, guarda o JWT na sessão da aba e restaura o usuário com `GET /api/auth/me` |
| **Leitura e validação do `.xlsx`** | `UploadView`, `RelatoriosView` | O SheetJS lê a planilha **no navegador**. A store `uploadStore` aplica as regras e monta o relatório por linha e coluna. Nada vai ao servidor nesta etapa |
| **Envio das linhas válidas** | `ImportacaoServidorView` | Só as linhas sem erro são convertidas em JSON e enviadas para `POST /api/uploads/validadas` |
| **Dashboards** | `DashboardView`, `HistoricoImportacoesView`, `RelatorioServidorView` | Lê o JSON que o Python calculou (`GET /api/dashboard`) e desenha cartões e gráficos. Enquanto o lote está em processamento, a tela se atualiza a cada 5 s |
| **Gestão de contas** | `AdminCadastrosView` | O administrador aprova, recusa ou bloqueia cadastros (`/api/admin/cadastros`) |
| **Gestão comercial** | `GestaoComercialView` | CRUD de clientes, consultores, serviços, contratos e insights (somente ADMIN) |

**O front-end não acessa o banco de dados.** Ele não tem driver, conexão ou senha do PostgreSQL. Tudo passa pela API Java, por HTTP, com o token no cabeçalho `Authorization`. Assim, as credenciais do banco nunca chegam ao navegador.

## Validar no front não substitui o servidor

A validação no navegador existe para **usabilidade**:

- o usuário vê os erros na hora, sem esperar o servidor e sem gastar banda enviando linhas ruins;
- cada erro aponta a linha do Excel, a coluna, o valor original e uma sugestão;
- o botão de envio só libera o que está correto, e a planilha original nunca é alterada.

Mas tudo o que roda no navegador **pode ser alterado** pelo usuário: pelo DevTools, por uma extensão ou por um `curl` direto na API. Por isso o back-end **valida tudo de novo** (Bean Validation no `ClienteDTO` + `ClienteValidacaoService`), e o Python ainda descarta o que não fizer sentido na limpeza. A regra é **never trust the client**: o front ajuda o usuário, e o servidor protege os dados.

O mesmo vale para as rotas: a guarda do Vue Router só esconde telas. Quem bloqueia de fato é o Spring Security, que exige o JWT e o perfil certo em cada requisição.

## Arquitetura: View → Store → Service → API

```mermaid
flowchart LR
    C["Componentes<br/>components/"] --> V["Views<br/>views/"]
    V -->|"ações e estado"| S["Stores Pinia<br/>stores/"]
    V -.->|"telas simples de leitura"| SV
    S -->|"chama"| SV["Services<br/>services/"]
    SV -->|"Axios + Bearer JWT"| API["API Spring Boot<br/>/api/..."]
    R["Vue Router<br/>router/index.js"] -.->|"auth.restaurarSessao()<br/>auth.usuario.perfil"| S
    U["Utils<br/>utils/"] --> S
```

| Camada | Responsabilidade | Não pode |
|---|---|---|
| **View** (`views/`) | Monta a tela, recebe eventos do usuário e mostra o estado | Falar com o `axios` diretamente |
| **Store** (`stores/`) | Guarda o estado compartilhado e as regras de tela (validação, contadores, envio) | Montar HTML |
| **Service** (`services/`) | Uma função por rota da API; trata erros e devolve mensagens legíveis | Guardar estado |
| **API** (`services/Api.js`) | Instância do Axios, endereço base, token e expiração da sessão | Conhecer as telas |

Telas que só leem dados e não compartilham estado (histórico, dashboard, recuperação de senha) chamam o service direto, sem uma store intermediária.

### Princípios usados

- **Separação de responsabilidades:** cada pasta tem um papel. A view não sabe a URL da API, e o service não sabe qual tela o chamou.
- **Componentização:** `BaseChart` desenha qualquer gráfico (barra, linha ou rosca) e `KpiCard` qualquer indicador. O dashboard reaproveita os dois em todos os gráficos.
- **Estado centralizado:** a planilha lida em `/app/upload` é a mesma vista em `/app/relatorios` e enviada em `/app/importacao-servidor`, porque as três telas usam a mesma `uploadStore`.
- **Fonte única da verdade para HTTP:** o token e o tratamento do `401` ficam em um só lugar (`Api.js`).
- **Carregamento sob demanda:** a maioria das telas é importada com `() => import(...)`, o que diminui o carregamento inicial.

## Estrutura de `src/`

```
src/
├── main.js                     # cria o app, registra Pinia e Router, trata sessão expirada e acorda a API
├── App.vue                     # componente raiz (<RouterView/>)
├── router/
│   └── index.js                # rotas e guarda de navegação (login e perfil ADMIN)
├── layouts/
│   └── AppLayout.vue           # moldura das telas internas: Header + Sidebar + conteúdo
├── views/                      # uma tela por arquivo
│   ├── HomeView.vue
│   ├── LoginView.vue · RegisterView.vue
│   ├── RecuperarSenhaView.vue · RedefinirSenhaView.vue · AlterarSenhaView.vue
│   ├── UploadView.vue          # escolher e validar a planilha
│   ├── RelatoriosView.vue      # relatório de validação
│   ├── ImportacaoServidorView.vue  # confirmar o envio ao servidor
│   ├── DashboardView.vue       # indicadores e gráficos do lote
│   ├── HistoricoImportacoesView.vue
│   ├── RelatorioServidorView.vue   # clientes e contratos gravados no banco
│   ├── AdminCadastrosView.vue  # aprovar, recusar e bloquear contas
│   └── GestaoComercialView.vue # CRUD comercial (ADMIN)
├── components/
│   ├── Header.vue · Sidebar.vue    # menu adaptado ao perfil
│   ├── BaseChart.vue           # gráfico Chart.js reutilizável
│   ├── KpiCard.vue             # cartão de indicador
│   └── PreviaPlanilha.vue      # prévia das linhas lidas
├── stores/
│   ├── auth.js                 # sessão do usuário
│   ├── uploadStore.js          # leitura, validação e envio da planilha
│   └── cadastros.js            # fila de aprovação de contas
├── services/
│   ├── Api.js                  # instância do Axios e interceptadores
│   ├── token.js                # guarda o JWT (sessionStorage + memória)
│   ├── auth.js · cadastros.js · uploads.js · comercial.js
│   └── requestApi.js           # fetch com mensagens de erro claras
├── utils/                      # funções puras: datas, moeda, modelos de planilha, exportação
└── assets/styles/              # style.css (Tailwind + paleta) e validation.css
```

Arquivos de exercícios das aulas, que **não são usados pelas telas**: `components/Tarefas.vue`, `stores/tarefas.js`, `components/CardIndicador.vue`, `components/AnaliseCientifica.vue` e `stores/planilha.js` (este só reexporta a `uploadStore` por compatibilidade).

## Mapa de arquivos por domínio

| Domínio | View | Store | Service | Rotas da API |
|---|---|---|---|---|
| Sessão | `LoginView`, `Header` | `auth.js` | `auth.js`, `token.js` | `POST /api/auth/login`, `GET /api/auth/me` |
| Cadastro e senha | `RegisterView`, `RecuperarSenhaView`, `RedefinirSenhaView`, `AlterarSenhaView` | — | `auth.js` | `POST /api/auth/cadastro`, `/recuperar-senha`, `/redefinir-senha`, `/alterar-senha` |
| Planilha (local) | `UploadView`, `RelatoriosView`, `PreviaPlanilha` | `uploadStore.js` | — | nenhuma: roda só no navegador |
| Planilha (envio) | `ImportacaoServidorView` | `uploadStore.js` | `uploads.js` | `POST /api/uploads/validadas` |
| Dashboard e histórico | `DashboardView`, `HistoricoImportacoesView`, `RelatorioServidorView` | — | `uploads.js` | `GET /api/dashboard`, `GET /api/uploads`, `GET /api/uploads/{id}/registros` |
| Gestão de contas | `AdminCadastrosView` | `cadastros.js` | `cadastros.js` | `GET /api/admin/cadastros`, `PATCH /api/admin/cadastros/{id}` |
| Gestão comercial | `GestaoComercialView` | — | `comercial.js` | `/api/v1/clientes`, `/consultores`, `/servicos`, `/contratos`, `/insights` |

## Pinia

As stores usam o formato **options** do Pinia: `state` (dados), `getters` (valores calculados) e `actions` (funções que mudam o estado e chamam a API).

### `stores/auth.js` · sessão

| Parte | Itens | Função |
|---|---|---|
| State | `usuario`, `carregando`, `erro` | Usuário logado (nome, e-mail e perfil) e situação da requisição |
| Actions | `login(email, senha)` | Chama o service, guarda o usuário e limpa a store de cadastros |
| | `logout()` | Descarta o token e limpa o estado |
| | `restaurarSessao()` | Ao abrir uma tela protegida, confere o token salvo com `GET /api/auth/me` |

O token fica no `sessionStorage` (chave `cti.jwt`) e em memória. Ele sobrevive a um recarregamento da aba, mas não fica salvo depois que o navegador fecha.

### `stores/uploadStore.js` · planilha

| Parte | Itens principais | Função |
|---|---|---|
| State | `nomeArquivo`, `nomeAba`, `cabecalhos`, `registros`, `erros`, `avisos`, `dadosTratados`, `carregando`, `enviando`, `erroEnvio`, `analiseSalva` | Dados lidos, ocorrências e situação do envio. Fica só na memória da sessão |
| Getters | `totalRegistros`, `totalComErro`, `totalValidos`, `percentualValidos`, `errosPorTipo`, `registrosValidos`, `colunasFaltantesServidor`, `podeImportarNoServidor` | Contadores do relatório e a decisão de liberar o envio |
| Actions | `importarArquivo(arquivo)` | Confere extensão e tamanho, lê a primeira aba com o SheetJS e valida |
| | `validarDados()` | Reaplica as regras sem acumular ocorrências repetidas |
| | `prepararPedidoEtl()` | Converte as linhas válidas no JSON do `ClienteDTO` do Java |
| | `enviarDados()` | Envia o pedido e guarda a resposta (`lote` + `rejeitadas`) |
| | `limpar()` | Reinicia a análise |

**Registros com erro** conta linhas distintas, e **total de erros** conta ocorrências, porque uma linha pode ter vários problemas.

### `stores/cadastros.js` · contas

Guarda a lista paginada de usuários, os totais por situação (`PENDENTE`, `APROVADO`, `RECUSADO`, `BLOQUEADO`) e as ações `carregar(filtro, pagina)` e `revisar(id, decisao)`. Um contador de versão descarta respostas antigas, para que um clique rápido em outro filtro não mostre a lista errada.

## Axios

Toda a comunicação passa por `services/Api.js`:

| Item | Comportamento |
|---|---|
| Endereço base | `VITE_BACKEND_ORIGIN` + `/api`. Vazio em desenvolvimento: o Vite faz o proxy de `/api` para o back-end |
| Tempo limite | 90 s (a API do Render pode estar "dormindo"). O envio da planilha usa 150 s, porque o Java espera o Python |
| Interceptador de requisição | Adiciona `Authorization: Bearer <token>`, exceto em login, cadastro e recuperação de senha |
| Interceptador de resposta | Em `401` (ou cadastro não aprovado) com o token atual, apaga o token e dispara o evento `cti:auth-expired`. O `main.js` limpa as stores e leva para `/login` |
| `acordarBackend()` | Faz um `GET /actuator/health` assim que o site abre, para a API acordar enquanto o usuário digita |

Os services transformam qualquer falha em uma frase para a tela: API fora do ar, tempo esgotado, ou a `message` que o back-end devolve no formato `{status, message, fields}`.

## Vue Router

O roteador usa `createWebHistory()` (URLs sem `#`). As telas internas ficam dentro de `/app`, com o `AppLayout`.

| Rota | Tela | Acesso |
|---|---|---|
| `/` | `HomeView` | Público |
| `/login`, `/cadastro`, `/recuperar-senha`, `/redefinir-senha` | Autenticação | Público |
| `/app/upload`, `/app/relatorios` | Validação local | Público: a validação funciona sem servidor |
| `/app/importacao-servidor` | Envio | A tela abre sem login, mas o envio exige token (a API responde `401`) |
| `/app/dashboard`, `/app/historico`, `/app/registros-servidor`, `/app/conta/senha` | Dados do servidor | Exige login |
| `/app/admin/cadastros`, `/app/gestao` | Administração | Exige perfil `ADMIN` |
| `/app/graficos` | — | Redireciona para o dashboard |
| qualquer outra | — | Redireciona para `/` |

A guarda `router.beforeEach` chama `auth.restaurarSessao()`. Sem usuário, leva para `/login`. Sem perfil `ADMIN` em rota de administração, leva para `/app/upload`.

## Validação da planilha

Arquivo `.xlsx`, `.xls` ou `.csv` de até **5 MB**, primeira aba, até **10.000 linhas** e **100 colunas**. Cabeçalhos vazios ou duplicados impedem a leitura. Cabeçalhos com acento, espaço ou sinônimo são reconhecidos (`Código Cliente` → `codigo`, `Razão Social` → `nome`).

Para enviar ao servidor, a planilha precisa das colunas `codigo`, `nome`, `consultor`, `segmento`, `nivel`, `faturamento`, `servicos_contratados` (ou `servico`) e `data_contratacao` (ou `data_inicio`). Regras do modelo de carteira anual (`sample-data/dados.xlsx`):

| Campo | Regra |
|---|---|
| Obrigatórios | Todos os oito acima preenchidos |
| `codigo` | Letras, números, `-` ou `_`, até 60 caracteres, sem repetir no arquivo |
| `segmento` | Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia (aceita `IND.`, `comercio`...) |
| `nivel` | `A`, `B` ou `C` |
| `faturamento` | Número não negativo, até duas casas decimais (aceita `R$ 1.850.000,50`) |
| `servicos_contratados` | Ao menos um, separados por `;` |
| `data_contratacao` | Data válida a partir de 1990 (`dd/mm/aaaa` ou `aaaa-mm-dd`); data futura gera aviso |
| `uf` | Duas letras, quando preenchida |

Sugestões de padronização (nome em maiúsculas, segmento abreviado) aparecem como **aviso**: não bloqueiam a linha e não alteram o arquivo.

## Configurar, rodar e publicar

**Pré-requisito:** Node.js 22+.

```powershell
# na raiz do repositório
npm install
npm run dev          # http://localhost:5173
npm test             # testes em tests/frontend (node --test)
npm run build        # gera dist/
npm run preview      # confere o build localmente
```

| Variável | Onde | Exemplo |
|---|---|---|
| `API_PROXY_TARGET` | `.env` local (lida pelo `vite.config.js`) | `http://127.0.0.1:8080` (padrão) |
| `VITE_BACKEND_ORIGIN` | Painel da Vercel | `https://cti-insights-api-h2md.onrender.com` (sem `/api` e sem `/` no final) |

Variáveis `VITE_` entram no código no momento do build: depois de mudar uma delas na Vercel, faça um novo deploy.

**Deploy na Vercel:** o `vercel.json` define o framework Vite, `npm run build` e a pasta `dist`. Ele também reescreve todas as rotas para `index.html`, o que permite abrir um endereço como `/app/dashboard` direto. No back-end, `CORS_ORIGIN` precisa conter o domínio da Vercel.

[⬆ Voltar ao topo](#cti-insights--front-end)
