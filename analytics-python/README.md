# CTI Insights · Ciência de dados

Serviço em **Python** responsável pelo **ETL** do CTI Insights. Ele recebe do back-end Java as linhas já validadas, limpa e padroniza os dados com pandas, calcula as estatísticas da carteira, escreve os insights em português e grava tudo no PostgreSQL. O dashboard do front-end mostra o JSON gravado por este serviço.

## Endereços

| | Produção | Local |
|---|---|---|
| Health check | https://cti-insights-etl-jkm2.onrender.com/saude | http://localhost:8000/saude |
| Swagger UI (testar as rotas) | https://cti-insights-etl-jkm2.onrender.com/docs | http://localhost:8000/docs |
| ReDoc (ler a especificação) | https://cti-insights-etl-jkm2.onrender.com/redoc | http://localhost:8000/redoc |

> O serviço está no plano gratuito do Render e "dorme" quando fica parado: o primeiro acesso pode levar até 1 minuto. O Java espera até 90 s pelo `/saude` antes de enviar um lote.

## Sumário

1. [Tecnologias](#tecnologias)
2. [Pipeline de um lote](#pipeline-de-um-lote)
3. [Limpeza e padronização](#limpeza-e-padronização--limpezapy)
4. [Regras de descarte](#regras-de-descarte)
5. [Análise estatística](#análise-estatística--analisepy)
6. [Insights em texto](#insights-em-texto--insightspy)
7. [Gravação no banco](#gravação-no-banco--bancopy)
8. [API](#api)
9. [Estrutura](#estrutura)
10. [Configurar e rodar](#configurar-e-rodar)
11. [Testes](#testes)

## Tecnologias

| Pacote | Versão | Uso |
|---|---|---|
| FastAPI | 0.162 | API HTTP; gera `/docs` e `/redoc` automaticamente |
| Uvicorn | 0.54 | Servidor ASGI que roda o FastAPI |
| Pydantic | (via FastAPI) | Valida o corpo de `POST /etl` (modelo `Pedido`) |
| pandas | 2.3 | Tabela dos dados: renomear colunas, agrupar, `explode`, quartis |
| NumPy | 1.26 / 2.4 | Base numérica do pandas e do SciPy (a versão depende do Python) |
| SciPy | 1.16 | Pearson, Spearman, Shapiro-Wilk e Qui-quadrado |
| SQLAlchemy | 2.1 | Conexão, transação e comandos SQL |
| psycopg (binary) | 3.3 | Driver do PostgreSQL usado pelo SQLAlchemy |
| python-dotenv | 1.2 | Lê o `.env` desta pasta |

Python **3.12** em produção (`Dockerfile.api`); 3.12 ou 3.13 localmente. As versões fixas estão em [`requirements.txt`](requirements.txt), que inclui também [`../python/requirements.txt`](../python/requirements.txt) (pandas, NumPy, SciPy, openpyxl).

## Pipeline de um lote

```mermaid
flowchart TD
    J["Back-end Spring<br/>POST /etl + X-ETL-Key"] --> A["api.py<br/>confere a chave (401)<br/>valida o corpo com Pydantic (422)"]
    A --> M["main.py · processar_lote()"]
    M --> R["banco.py · reservar_lote()<br/>PENDENTE → PROCESSANDO"]
    R --> L["limpeza.py · tratar()<br/>padroniza e descarta linhas ruins"]
    L --> C["analise.py · calcular()<br/>estatísticas e agrupamentos"]
    C --> I["insights.py · gerar_insights()<br/>frases em português"]
    I --> G["banco.py · gravar_resultado()<br/>uma única transação"]
    G --> OK["upload_lote = PROCESSADO<br/>resposta 200 {ok: true, loteId}"]
    G --> DB[("PostgreSQL")]
    L -. "exceção" .-> E["banco.py · marcar_erro()<br/>upload_lote = ERRO + motivo<br/>resposta 500"]
    C -. "exceção" .-> E
    G -. "exceção (ROLLBACK)" .-> E
```

1. O Java cria o lote `PENDENTE` e chama `POST /etl` com `loteId` e as linhas válidas.
2. `reservar_lote` só passa de `PENDENTE` para `PROCESSANDO` se o lote ainda estiver pendente. Um segundo pedido para o mesmo lote recebe `409`, o que evita processar duas vezes.
3. `tratar` limpa e separa as linhas aceitas das rejeitadas. Se nenhuma sobrar, o lote vira `ERRO`.
4. `calcular` monta o JSON do dashboard e chama `gerar_insights`.
5. `gravar_resultado` grava tudo de uma vez. Qualquer falha desfaz a transação e marca o lote como `ERRO` com o motivo, que aparece no dashboard.

O serviço **não devolve os números ao Java**: ele grava no banco e responde só que terminou. O Java lê o resultado de `estatistica_lote` quando o dashboard pede.

## Limpeza e padronização · `limpeza.py`

A função principal é `tratar(bruto)`. Ela recebe um `DataFrame` com as linhas do Java e devolve um `ResultadoTransformacao` com a tabela limpa, as linhas rejeitadas (com o motivo), os avisos e a contagem de correções.

### Nomes das colunas

O Java envia em *camelCase*. `snake_case()` converte, e um dicionário de sinônimos leva ao nome interno: `codigoCliente` → `codigo_cliente`, `nomeCliente` → `nome_cliente`, `nivel` → `nivel_cliente`, `servicos` → `servicos_contratados`, `data_inicio` → `data_contratacao`.

### Regras e exemplos (antes → depois)

Os exemplos abaixo foram gerados executando as próprias funções do módulo.

| Dado | Função | Regra | Antes → depois |
|---|---|---|---|
| Textos em geral | `limpar_texto` | Tira espaços nas pontas e repetidos; `nan`, `None` e `NaT` viram vazio | `"  Metalúrgica   Horizonte "` → `"Metalúrgica Horizonte"` |
| Consultor e cidade | `titulo` | Nome próprio: primeira letra maiúscula em cada palavra | `"  ANA   DE SOUZA "` → `"Ana de Souza"` |
| Preposições | `titulo` | `da`, `de`, `do`, `das`, `dos` e `e` ficam em minúsculo (exceto na primeira palavra) | `"carlos da silva e lima"` → `"Carlos da Silva e Lima"` |
| Segmento (sinônimos) | `padronizar_segmento` | Remove acentos e pontuação, procura no dicionário `SEGMENTOS` | `"IND."` → `"Indústria"` · `"industrial"` → `"Indústria"` · `"Comercio"` → `"Comércio"` · `"ti"` → `"Tecnologia"` · `"saude"` → `"Saúde"` · `"agro"` → `"Agronegócio"` |
| Segmento desconhecido | `padronizar_segmento` | Não está no dicionário: mantém o texto em formato de título (não descarta) | `"Moda Praia"` → `"Moda Praia"` |
| Serviços | `padronizar_servicos` | Separa por `;` ou `\|`, remove repetidos (ignorando maiúsculas e acentos), primeira letra maiúscula | `"internet dedicada; Firewall;INTERNET DEDICADA"` → `["Internet dedicada", "Firewall"]` · `"Backup\|Cloud"` → `["Backup", "Cloud"]` |
| Valores (R$) | `parse_numero` | Tira `R$` e espaços; o último separador (`,` ou `.`) é o decimal; aceita no máximo 2 casas | `"R$ 1.850.000,50"` → `1850000.5` · `"780.000,00"` → `780000.0` · `"1,850,000.50"` → `1850000.5` · `1250000` → `1250000.0` |
| Valores inválidos | `parse_numero` | Texto que não é número, ou com mais de 2 casas, vira `None` (e a linha é rejeitada) | `"abc"` → `None` · `"12,345"` → `None` |
| Datas | `parse_data` | Aceita `aaaa-mm-dd`, `aaaa-mm-dd hh:mm:ss`, `aaaa-mm-ddT...` e `dd/mm/aaaa` | `"15/02/2025"` → `2025-02-15` · `"2025-01-15T00:00:00"` → `2025-01-15` |
| Datas inexistentes | `parse_data` | Dia ou mês impossível vira `None` (e a linha é rejeitada) | `"31/02/2025"` → `None` · `"2025-13-01"` → `None` |
| Código, nível, UF, status | `.upper()` | Maiúsculas | `"cti001"` → `"CTI001"` · `"b"` → `"B"` · `"sp"` → `"SP"` |
| Status do contrato | — | Vazio vira `ATIVO` | `""` → `"ATIVO"` |

Também é criada a coluna `mes` (`aaaa-mm`), usada nos gráficos por mês. Cada correção feita em consultor, segmento, nível ou nome é contada e aparece no bloco `qualidade` do JSON (`correcoesSegmento`, `correcoesConsultor`...), junto da lista `segmentosOriginais` (texto original → padronizado → ocorrências).

## Regras de descarte

O Java já revalidou as linhas, mas o Python confere de novo depois de padronizar. Uma linha é **rejeitada** (não é gravada) quando:

| Motivo | Exemplo |
|---|---|
| código do cliente vazio | `""` |
| código do cliente repetido no lote | a segunda linha com `CTI001` (vale a primeira) |
| nome do cliente, consultor ou segmento vazio | `""` |
| nível diferente de A, B ou C | `"D"` |
| faturamento anual inválido ou negativo | `"-5"`, `"abc"` |
| nenhum serviço contratado | `""` ou `";;"` |
| data de contratação inválida | `"31/02/2025"` |
| UF sem 2 letras | `"SPP"` |
| valor do serviço negativo | `"-1"` |
| status do contrato fora de ATIVO, PENDENTE ou CANCELADO | `"SUSPENSO"` |

Todos os motivos de uma linha são juntados com `;`. Exemplo real de saída:

```json
{ "linha": 3, "codigoCliente": "CTI001",
  "motivo": "código do cliente repetido no lote; nível deve ser A, B ou C; faturamento anual inválido; nenhum serviço contratado; data de contratação inválida; UF deve ter 2 letras" }
```

Cidade vazia **não** descarta a linha: gera só o aviso "cidade não informada".

## Análise estatística · `analise.py`

A função `calcular(res, linhas_recebidas, invalidas, com_aviso)` devolve o JSON do dashboard. As medidas são calculadas sobre o **faturamento anual** das linhas aceitas.

| Medida | Chave no JSON | Como é calculada |
|---|---|---|
| Total | `resumo.total` | Soma (`serie.sum()`) |
| Média | `resumo.media` | `serie.mean()` |
| Mediana | `resumo.mediana` | `serie.median()`: o valor do meio; não é puxada por clientes muito grandes |
| Desvio padrão | `resumo.desvioPadrao` | `serie.std()`: **amostral** (divide por n − 1). Com 1 cliente fica `null` |
| Mínimo e máximo | `resumo.minimo`, `resumo.maximo` | `serie.min()`, `serie.max()` |
| Amplitude | `resumo.amplitude` | `máximo − mínimo` |
| Coeficiente de variação | `resumo.coeficienteVariacao` | `desvio padrão ÷ média` (fração com 3 casas: `0.844` = 84,4%) |
| Quartis | `resumo.q1`, `resumo.q3` | `serie.quantile(0.25)` e `serie.quantile(0.75)` (interpolação linear do pandas). Q2 é a mediana |

Resultado com a planilha de exemplo `sample-data/dados.xlsx` (32 clientes aceitos):

| Total | Média | Mediana | Desvio padrão | Mínimo | Máximo | Amplitude | CV | Q1 | Q3 |
|---|---|---|---|---|---|---|---|---|---|
| R$ 72.360.000,00 | R$ 2.261.250,00 | R$ 1.470.000,00 | R$ 1.909.013,85 | R$ 390.000,00 | R$ 7.200.000,00 | R$ 6.810.000,00 | 0,844 | R$ 862.500,00 | R$ 3.175.000,00 |

A média bem acima da mediana e o CV de 84% mostram uma carteira concentrada: poucos clientes grandes puxam a média para cima.

### Outros blocos do JSON

| Bloco | Conteúdo |
|---|---|
| `resumo` | As medidas acima + linhas recebidas, inválidas no Java, rejeitadas no Python, com aviso, correções, clientes, contratos, consultores, média de serviços por cliente e os mais frequentes |
| `porSegmento`, `porNivel`, `porConsultor` | Por grupo: clientes, % de clientes, faturamento total, % do faturamento, média, mediana, desvio padrão, mínimo e máximo |
| `porServico` | Clientes que contrataram cada serviço, percentual e faturamento médio |
| `porMes` | Clientes, faturamento, acumulado e contratos por mês; meses sem contratação aparecem com zero (`pd.period_range`) |
| `topClientes` | Os 5 maiores faturamentos |
| `moda` | Segmento, nível e serviço mais frequentes |
| `correlacao` | Pearson e Spearman entre a quantidade de serviços e o faturamento, com força (fraca, moderada ou forte), sentido e significância (p < 0,05). Exige 3+ clientes com variação |
| `testes.shapiroWilk` | Normalidade do faturamento (aplicado entre 3 e 5.000 valores com variação) |
| `testes.quiQuadrado` | Associação entre segmento e nível; avisa quando há frequência esperada menor que 5 |
| `qualidade` | Linhas recebidas, válidas e inválidas, avisos e as correções por campo |
| `rejeitadas` | Até 200 linhas rejeitadas, com o motivo |
| `insights` | As frases geradas em `insights.py` |

`p > 0,05` não prova normalidade nem independência: só indica que os dados não dão evidência contra. Se o SciPy falhar, esses blocos voltam com `disponivel: false` e o motivo, sem derrubar o ETL.

## Insights em texto · `insights.py`

`gerar_insights(resultado)` lê o JSON calculado e escreve frases como estas (saída real com `dados.xlsx`):

- *"O segmento Comércio concentra 8 clientes (25,0% da carteira)."*
- *"O segmento Indústria tem o maior faturamento médio: R$ 3.995.714,29."*
- *"Clientes nível A são 40,6% da carteira e respondem por 74,0% do faturamento."*

Também gera: o serviço mais contratado, o mês com mais clientes, quanto os 5 maiores clientes representam do total, o alerta quando a média passa de 1,2 × a mediana, a interpretação da correlação e quantas linhas ficaram fora da análise. `brl()` formata os valores no padrão brasileiro (`R$ 1.234,56`).

## Gravação no banco · `banco.py`

É o **único módulo que acessa o banco**. Tudo de um lote é gravado em uma só transação (`engine.begin()`): se algo falhar no meio, o PostgreSQL desfaz.

| Tabela | O que grava |
|---|---|
| `upload_lote` | Status (`PROCESSANDO`, `PROCESSADO` ou `ERRO`), linhas válidas, rejeitadas pelo ETL e mensagem de erro |
| `segmento` | Nomes padronizados, sem repetir (`ON CONFLICT DO NOTHING`) |
| `consultor` | Reaproveitado pelo e-mail gerado a partir do nome (`anasouza@cti.local`), o mesmo critério do Java |
| `servico` | Reaproveitado pelo nome |
| `cliente` | Inserido ou atualizado pelo `codigo_cti` (`ON CONFLICT DO UPDATE`); `lote_id` aponta para o lote mais recente |
| `contrato` | Uma linha por serviço contratado; reenviar a mesma planilha atualiza em vez de duplicar |
| `estatistica_lote` | O JSON completo de `analise.py`, lido pelo dashboard |

Clientes e contratos são enviados em bloco com `jsonb_to_recordset`, então o número de comandos não cresce com o número de linhas. Isso deixou o ETL rápido mesmo com o banco remoto no Azure. `garantir_tabelas` cria as tabelas do ETL que faltarem, e o `pool_pre_ping` refaz conexões que o Neon ou o Azure tenham fechado.

## API

| Método | Rota | Chave `X-ETL-Key` | Função |
|---|---|---|---|
| `GET` | `/saude` | Não | `{"status": "ok"}`; o Java chama antes de cada lote |
| `POST` | `/etl` | **Sim** | Processa e grava um lote (chamado só pelo Java) |
| `POST` | `/testar` | Não | Limpa e calcula uma lista de linhas e devolve o JSON, **sem gravar** |
| `GET` | `/lotes` | **Sim** | Últimos 50 lotes gravados |

A chave é conferida com `hmac.compare_digest` em uma dependência que roda **antes** da validação do corpo: sem a chave, a resposta é `401`, e não um `422` que revelaria o formato esperado. Se `ETL_API_KEY` estiver vazia, a chave não é exigida (use só em testes locais).

### `POST /etl`

| Campo | Tipo | Regra (Pydantic) |
|---|---|---|
| `loteId` | inteiro | Opcional, > 0. Sem ele, o próprio Python cria um lote `PENDENTE` |
| `arquivoNome` | texto | Até 255 caracteres |
| `recebidas` | inteiro | 0 a 10.000 |
| `invalidas`, `comAviso` | inteiro | ≥ 0 |
| `enviadoPor` | texto | Opcional, e-mail de quem enviou |
| `linhas` | lista de objetos | 1 a 10.000 linhas, em *camelCase* (`codigoCliente`, `nomeCliente`, `consultor`, `segmento`, `nivelCliente`, `faturamentoAnual`, `servicosContratados`, `dataContratacao`, `cidade`, `uf`, `valorServico`, `statusContrato`) |

| Código | Situação |
|---|---|
| `200` | `{"ok": true, "loteId": 9}` |
| `401` | Chave ausente ou incorreta |
| `409` | Lote inexistente ou que não está `PENDENTE` |
| `422` | Corpo fora do formato (por exemplo, `linhas` vazia) |
| `500` | Falha no ETL; o lote fica `ERRO` com o motivo |

## Estrutura

| Arquivo | Responsabilidade |
|---|---|
| `api.py` | Rotas FastAPI, modelo `Pedido` (Pydantic) e conferência da chave |
| `main.py` | `processar_lote`: reservar → tratar → calcular → gravar; erro marca `ERRO` |
| `limpeza.py` | `tratar`, `titulo`, `padronizar_segmento`, `padronizar_servicos`, `parse_numero`, `parse_data` |
| `analise.py` | `calcular`: estatísticas, agrupamentos, correlação e testes |
| `insights.py` | `gerar_insights` e `brl` |
| `banco.py` | Engine SQLAlchemy, reserva, gravação em transação, erro e listagem de lotes |
| `config.py` | Lê o `.env` e monta a URL `postgresql+psycopg://` (ou usa `DATABASE_URL` pronta) |
| `testar_conexao.py` | Mostra "Conectou!" quando o banco do `.env` responde |
| `amostras/clientes.json` | Linhas de exemplo para `POST /testar` |
| `Dockerfile.api` | Imagem do Render (Python 3.12 slim + Uvicorn) |
| `analise_cti.py`, `pipeline.py`, `validacao.py`, `estatistica.py`, `graficos.py`, `carteira_anual.py`, `api_client.py` | Análise independente por linha de comando (CSV, PNG e `insights.txt`) e módulos do fluxo legado `POST /api/v1/imports`. Não fazem parte do ETL acima |

## Configurar e rodar

Copie `.env.example` para `.env` nesta pasta e preencha:

| Variável | Descrição |
|---|---|
| `DB_HOST` | Servidor do banco (`localhost`, host do Neon ou `SERVIDOR.postgres.database.azure.com`) |
| `DB_PORT` | Normalmente `5432` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Banco e credenciais |
| `DB_SSLMODE` | `prefer` local; `require` no Neon e no Azure |
| `ETL_API_KEY` | Chave do cabeçalho `X-ETL-Key`; **igual** à do back-end |
| `DATABASE_URL` | Opcional: URL completa `postgresql://...`, que tem prioridade sobre os campos acima |

```powershell
cd analytics-python
python -m venv .venv
.venv\Scripts\Activate.ps1            # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                # e preencha
python testar_conexao.py              # "Conectou!"
uvicorn api:app --port 8000
```

O pandas e o SciPy levam alguns segundos para carregar na primeira vez. No Windows, prefira criar o ambiente virtual fora de uma pasta sincronizada pelo OneDrive.

**Deploy:** o serviço `cti-insights-etl` do [`render.yaml`](../render.yaml) usa o `Dockerfile.api`, com health check em `/saude`. No painel do Render, preencha `DB_HOST`, `DB_NAME`, `DB_USER` e `DB_PASSWORD`. A `ETL_API_KEY` vem de um grupo de variáveis compartilhado com o Java. No Azure PostgreSQL, libere no firewall os IPs de saída do Render.

## Testes

```powershell
# na raiz do repositório
python -m unittest discover -s tests/analytics
```

Os testes não precisam de banco e conferem a limpeza (tabela de exemplos), o formato *camelCase* do Java, os números da planilha de exemplo (38 recebidas, 32 clientes, 61 contratos, média 2.261.250,00, amplitude = máximo − mínimo e as 6 linhas rejeitadas), as chaves do JSON, as frases e a API com o `TestClient`.

Para testar sem gravar nada, abra `/docs`, escolha `POST /testar` e cole o conteúdo de `amostras/clientes.json`. Para conferir uma planilha processada no banco:

```sql
SELECT id, status, mensagem FROM upload_lote ORDER BY id DESC;
SELECT COUNT(*) FROM cliente  WHERE lote_id = 1;                                        -- 32
SELECT COUNT(*) FROM contrato WHERE lote_id = 1;                                        -- 61
SELECT resultado::json -> 'resumo' ->> 'amplitude' FROM estatistica_lote WHERE lote_id = 1;  -- 6810000.0
```

Lotes processados antes da inclusão da amplitude não têm essa chave: envie a planilha de novo para recalcular.

[⬆ Voltar ao topo](#cti-insights--ciência-de-dados)
