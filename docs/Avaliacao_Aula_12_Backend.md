# Avaliação do projeto em relação aos slides da Aula 12

Data: 16/11/2026. Versão avaliada: commit `cd98a53`.

Material: `C:/Users/Rogerio Bertolino/Downloads/A12DESB -2026 (1).pdf`, 66 páginas, professor Daniel Vieira. Foram lidos o texto extraível e as imagens dos slides técnicos. Comandos e exemplos do PDF foram tratados como conteúdo de referência; não foram executadas instruções de alteração do banco ou da aplicação contidas no documento.

## Parecer

O projeto implementa o fluxo funcional principal ensinado e o desafio GET `/lotes`. Não é uma reprodução literal de todas as telas, caminhos e trechos de código. O ponto técnico que não existe como descrito no slide 35 é uma fila de processamento: o projeto faz uma chamada HTTP síncrona após o commit do lote.

**Pendência operacional atual:** em 16/11/2026, as duas tentativas de consulta somente de leitura ao Azure falharam por timeout, uma pelo driver Python e outra pelo cliente PostgreSQL. Não foi possível confirmar as contagens, um lote PROCESSADO ou o retorno real de `/lotes` a partir do Azure nesta revisão. Isso não demonstra senha incorreta nem ausência de tabelas; a causa da indisponibilidade não foi determinada. A validação bem-sucedida de 12/11 é histórica e não comprova a conectividade de hoje.

A conclusão de implementação não equivale à comprovação de todos os passos de uma apresentação ao vivo. A leitura visual do dashboard com os números do Azure e a persistência de um lote de demonstração precisam ser verificadas separadamente. Esta revisão não inseriu dados no Azure nem alterou o código da aplicação.

## Comparação dos conteúdos

| Páginas | Conteúdo dos slides | Situação no projeto e evidências |
|---|---|---|
| 1–2 | Apresentação e agenda | Conteúdo introdutório, sem requisito de implementação. |
| 3–4 | Vue → Spring → HTTP JSON → FastAPI → pandas → SQLAlchemy → PostgreSQL → dashboard | Implementado no fluxo da planilha da aula. `uploadStore.enviarDados` escolhe esse fluxo quando há serviços contratados e data de contratação. Outros modelos continuam usando o pipeline anterior. |
| 5–7, 22–23 | Pastas e separação de responsabilidades | Atende com organização alternativa: Vue em `src/` na raiz, Java em `backend/`, Python em `analytics-python/`, SQL em `database/` e documentação em `docs/`. Ambiente utilizado: `.venv-analytics` na raiz. |
| 7–10 | Controllers, Services, DTOs, Models, Repositories e segurança | Presentes, inclusive `UploadController`, `UploadService`, `ClienteDTO`, `ClienteValidacaoService`, `UsuarioRepository` e `SecurityConfig`. |
| 8–11, 45–48 | Receber JSON, revalidar linhas e enviar somente aprovadas | Implementado em POST `/api/uploads/validadas`, contagens conferidas pelo serviço, validação por DTO e regras adicionais. `PythonEtlService` envia campos compatíveis com o modelo Pydantic. |
| 11, 17–19, 25, 35 | Java e Python como serviços separados, ETL_URL e X-ETL-Key | Implementado por `HttpClient`, `ETL_URL`, `ETL_API_KEY`, consulta prévia a `/saude`, timeout e atualização do lote em caso de erro. A chamada principal não executa um arquivo Python local. |
| 12–16 | FastAPI, tipos, Pydantic e documentação automática | Implementados `FastAPI`, `Pedido(BaseModel)` e `/docs`. Há limites adicionais para contagens, quantidade de linhas e tamanho de campos. |
| 20–21, 27–28 | Ambiente virtual, dependências e .env | Presentes os pacotes exigidos e os exemplos de configuração. O ambiente tem nome/local diferentes dos exemplos. `.env` e ambientes virtuais ficam fora do Git. |
| 24–26, 29, 49 | ETL, camelCase/snake_case e padronização de campos | Implementados `tratar`, `limpar_texto`, `titulo`, `padronizar_segmento`, `padronizar_servicos`, `parse_numero`, `parse_data` e `ResultadoTransformacao`. As linhas originais e rejeições são identificáveis. |
| 30, 50 | Média, mediana, desvio, quartis, agrupamentos, moda e correlação | Implementados em `analise.py`. Inclui listas por segmento, nível, consultor, serviço e mês, top 5 e campos JSON da aula. Há extras como Spearman, Shapiro-Wilk e qui-quadrado. |
| 31 | Insights e formatação em português | `gerar_insights`, `brl` e `_virg` presentes, sem acesso ao banco nesse módulo. |
| 32–33, 51–52 | Reservar, tratar, calcular, gravar, transação e erro | Implementado em `main.py` e `banco.py`. O fluxo normal cria PENDENTE no Spring, reserva como PROCESSANDO no Python e termina PROCESSADO/ERRO. Dados e estatística são gravados na mesma transação, com parâmetros SQL. |
| 34, 42–44, 53, 55, 57 | `/saude`, `/etl`, `/testar`, `/docs` e Uvicorn | Todas as rotas estão presentes. `/testar` calcula sem persistir; `/etl` grava; `/saude` apenas responde ao teste de disponibilidade. |
| 35 | Envio depois do commit e colocação em fila | Parcial: AFTER_COMMIT existe; fila/worker assíncrono não. `aoValidar` chama `executar` diretamente, que aguarda `http.send`. |
| 36–37, 56, 62–64 | Três processos, amostra JSON e planilha | Suportados. O frontend é iniciado na raiz, não em `frontend/`. `npm start` automatiza os três processos. Para execução manual, é necessário fornecer as variáveis reais de banco e JWT ao Spring. |
| 38, 40–41, 54, 58–59 | PostgreSQL Azure, SSL, tabelas e conferência dos resultados | Implementação e migração estão no projeto. As consultas de exemplo precisam usar os nomes reais das colunas; há consultas adaptadas em `database/conferencia_aula.sql`. O teste Azure anterior foi revertido, portanto não constitui um lote permanente de demonstração. |
| 39 | Dashboard com Chart.js, indicadores e cinco gráficos | Implementado em `/app/dashboard`, com seis gráficos, insights e tabela de top 5. `BaseChart` instancia Chart.js e recebe rótulos/valores. Não foi realizada inspeção do dashboard em navegador nesta revisão. |
| 40 | Python indisponível resulta em lote ERRO | Implementado e coberto nos testes Java com serviço HTTP de teste. Não foi desligado um serviço real nem enviado lote ao Azure para simular falha nesta revisão. |
| 60–61 | Desafio GET `/lotes` no `/docs` | Implementado. Acrescenta chave opcional, ordenação e limite de 50 lotes. Não falta implementar esse desafio. |
| 65–66 | Referências e encerramento | Referências de estudo, sem recurso adicional a implementar. |

## Diferenças que merecem atenção

### 1. A referência mistura dois modelos de criação do lote

Os slides 33–35 apresentam um lote já salvo e enviado por ID; os slides 18, 23, 48, 51 e 59 também descrevem o Python criando esse lote. O projeto suporta os dois caminhos: normalmente o Spring cria o lote e envia `loteId`; se o POST Python não traz o ID, a API cria PENDENTE antes de processá-lo. Isso não é ausência de ETL.

### 2. Fila não implementada

Se a avaliação exigir literalmente o envio "na fila" do slide 35, esse item está pendente. Se exigir somente comunicação HTTP entre os serviços depois do commit, o projeto atende. O comportamento atual mantém a requisição aguardando o Python e trata o timeout.

### 3. Comandos e SQL dos slides não podem ser copiados sem adaptação

- Frontend na raiz: executar `npm run dev` ali, sem `cd frontend`.
- Ambiente Python existente: ativar `.venv-analytics` na raiz ou chamar seu interpretador diretamente.
- Rota da tela: `/app/dashboard`, em vez de `/dashboard`.
- Banco: `usuarios`, `cliente.id_cliente`, `cliente.nome_empresa`, `contrato.id_cliente`, `contrato.id_servico` e `contrato.data_inicio`.
- Os slides usam em alguns exemplos `usuario`, `cliente.id`, `cliente.nome`, `contrato.cliente_id` e `data_contratacao`. A consulta JOIN da página 38 e a seleção de `nome` da página 58 não correspondem ao schema atual.
- O roteiro de três terminais do README deixa parte das variáveis do backend abreviadas. Apenas `DATABASE_PASSWORD` não configura o Azure: `DATABASE_URL`, `DATABASE_USER` e uma chave JWT válida também são necessários. O inicializador automático já fornece esses valores.

### 4. Contagens dependem do lote e do banco existente

32 clientes, 61 contratos e quatro consultores referem-se à amostra da aula. O banco já tinha dois consultores antes da migração; a contagem global de consultores não precisa ser quatro. Reenvios atualizam clientes por código e podem reassociar seus `lote_id`, portanto o JSON de `estatistica_lote` é a evidência mais estável para os números de cada processamento. Não se deve apagar dados para forçar igualdade com uma captura do slide.

## Verificações executadas nesta revisão

- Frontend: **57 testes aprovados**.
- Python: **18 testes aprovados**, incluindo amostra, limpeza, cálculos e API com banco simulado.
- Backend: **35 testes encontrados; 33 aprovados e 2 ignorados; nenhuma falha ou erro**. Os dois condicionais exigem `CTI_FULL_PIPELINE=true` e usam o pipeline anterior com Python real. O teste de integração HTTP do ETL utiliza um servidor Python simulado.
- Compilação Vite: **concluída**, com aviso sobre tamanho de bundle.
- A amostra confirma **38 linhas, 32 válidas, 6 inválidas, 61 contratos e média de R$ 2.261.250,00**.
- TestClient do FastAPI: `/saude`, `/docs` e OpenAPI respondem 200; OpenAPI contém `/etl`, `/lotes`, `/saude` e `/testar`. O teste adicional de `/lotes` confirma 401 sem chave e 200 com chave usando resposta de banco simulada. Essa verificação não equivale a uma consulta real ao Azure.
- Azure em modo somente de leitura: **timeout de conexão nas duas tentativas**; nenhum registro inserido, alterado ou removido.
- Esta execução dos testes não comprova sozinha a jornada completa Vue → Spring → FastAPI real → Azure → dashboard visual.

## Recomendações para a apresentação

1. Restabelecer a conexão ao Azure e só então demonstrar o fluxo da planilha `sample-data/dados.xlsx`, identificando claramente os três processos.
2. Mostrar `/saude`, `/docs`, `/testar` e GET `/lotes`; quando a chave estiver configurada, informar `X-ETL-Key` no teste.
3. Demonstrar um upload real e conferir o mesmo lote no SQL adaptado e no dashboard.
4. Explicar que PENDENTE no Java e PROCESSANDO no Python são duas etapas do mesmo lote.
5. Se exigido pelo professor, implementar uma fila real em uma tarefa específica; não chamar o evento síncrono de fila.

Foi criado apenas este relatório. Código de aplicação, banco e histórico Git não foram alterados pela avaliação.
