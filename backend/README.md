# CTI Insights · Back-end

> **Spring Boot 3.5 · Java 25** · autenticação JWT, autorização por perfil, revalidação da planilha e envio ao serviço Python

![Java](https://img.shields.io/badge/Java-25-orange) ![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.5.16-6DB33F) ![JWT](https://img.shields.io/badge/Auth-JWT%20HS256-blue) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Azure%20%7C%20Neon-336791)

**API em produção:** https://cti-insights-api-h2md.onrender.com (saúde em [`/api/health`](https://cti-insights-api-h2md.onrender.com/api/health) e [`/actuator/health`](https://cti-insights-api-h2md.onrender.com/actuator/health))

## Sumário

1. [Tecnologias](#tecnologias)
2. [Funções e regra de ouro](#funções-e-regra-de-ouro)
3. [O que o Java grava (e o que não grava)](#o-que-o-java-grava-e-o-que-não-grava)
4. [Arquitetura em camadas](#arquitetura-em-camadas)
5. [O caminho de um upload](#o-caminho-de-um-upload)
6. [Boas práticas aplicadas](#boas-práticas-aplicadas)
7. [Mapa das classes](#mapa-das-classes)
8. [Endpoints](#endpoints)
9. [Configurar e rodar](#configurar-e-rodar)
10. [Deploy](#deploy)
11. [Testes](#testes)

## Tecnologias

| Biblioteca | Uso |
|---|---|
| Java 25 (JDK) | Linguagem. O enunciado cita Java 21; o projeto foi atualizado para o 25 e compila com `--release 25` |
| Spring Boot 3.5.16 | Base da aplicação (`spring-boot-starter-parent`) |
| Spring Web | Controllers REST e servidor Tomcat embutido |
| Spring Security | Filtro JWT, autorização por perfil, BCrypt e CORS |
| Spring Data JPA / Hibernate | Repositórios e mapeamento das tabelas |
| Bean Validation (Jakarta) | `@NotBlank`, `@Pattern`, `@Digits`... nos DTOs |
| JJWT 0.12.6 | Geração e leitura do token (HS256) |
| Driver JDBC do PostgreSQL 42.7 | Conexão com o banco (Azure, Neon ou local) |
| Spring Boot Actuator | `/actuator/health`, usado pelo health check do Render |
| Spring Mail | E-mail de recuperação de senha (opcional, via SMTP) |
| `java.net.http.HttpClient` | Chamada ao serviço Python (`POST /etl`), sem biblioteca extra |
| JUnit 5 + H2 | Testes de integração com banco em memória |

O Spring Boot não é instalado à parte: o Maven Wrapper (`mvnw`) baixa o Maven, e o Maven baixa tudo a partir do `pom.xml`.

## Funções e regra de ouro

O back-end é a **camada de segurança e de regras** do sistema. Ele fica entre o site (Vue) e o serviço de dados (Python):

| # | Função | Como |
|---|---|---|
| 1 | **Autenticação** | Cadastro com senha em **BCrypt**, login que devolve um **JWT** (HS256, 30 min), recuperação de senha por link de uso único (30 min) |
| 2 | **Autorização** | Spring Security: rotas públicas, rotas para qualquer usuário logado e rotas só para `ADMIN`. Conta `PENDENTE`, `RECUSADO` ou `BLOQUEADO` não entra |
| 3 | **Validação no servidor** | Cada linha da planilha é conferida de novo: anotações do `ClienteDTO` + `ClienteValidacaoService` (código repetido, data inexistente ou futura). Também confere se as contagens enviadas pelo front fecham |
| 4 | **Chamada ao Python** | Depois de gravar o lote, o `PythonEtlService` pergunta `GET /saude` e envia as linhas válidas para `POST /etl`, com a chave `X-ETL-Key` |

### Regra de ouro: *never trust the client*

Tudo o que vem do navegador pode ter sido alterado. Por isso o servidor:

- **valida de novo cada linha**, mesmo que o Vue já tenha validado. Uma linha ruim é rejeitada sozinha, sem derrubar o lote, e volta na lista `rejeitadas` com o número da linha e os motivos;
- **não aceita o perfil vindo do cliente**: todo cadastro público nasce `USER`;
- **lê o usuário do token**, não do corpo da requisição (o `enviadoPor` do lote vem do `Authentication`);
- **confere as contagens**: `recebidas` precisa ser igual a linhas enviadas + inválidas;
- **não revela se um e-mail existe**: e-mail inexistente e senha errada recebem a mesma resposta `401`, e o BCrypt roda nos dois casos (com um hash falso), para o tempo de resposta não denunciar;
- **não expõe detalhes técnicos**: erros inesperados voltam como `500` com um código de referência; a pilha fica só no log.

## O que o Java grava (e o que não grava)

O enunciado pede que o Java grave só o usuário e deixe os dados analíticos com o Python. **No fluxo da planilha, é isso que acontece:** o Java não grava cliente, contrato nem estatística. O Python faz isso.

O projeto tem funções extras, e nelas o Java também grava. Para que a documentação seja fiel ao código:

| Tabela | O Java grava? | Quando |
|---|---|---|
| `usuarios` | **Sim** | Cadastro, aprovação, troca e recuperação de senha |
| `upload_lote` | **Só o controle** | Cria o lote `PENDENTE` com as contagens e marca `ERRO` se o Python falhar. Quem muda para `PROCESSANDO` e `PROCESSADO` é o Python |
| `telemetria` | Sim | Auditoria de cada upload (quem enviou, quando, sucesso ou erro) |
| `cliente`, `consultor`, `servico`, `contrato`, `insight` | Só na **gestão comercial** | Telas de CRUD em `/api/v1/...`, usadas pelo administrador. **Não** fazem parte do fluxo da planilha |
| `estatistica_lote` | **Não**, só lê | O dashboard lê o JSON que o Python gravou |
| `import_batch`, `imported_record` | Sim, no fluxo **legado** | `POST /api/v1/imports` (upload multipart antigo), mantido por compatibilidade e não usado pelas telas |

## Arquitetura em camadas

```
backend/
├── pom.xml                     # dependências (Maven)
├── mvnw, mvnw.cmd              # Maven Wrapper
├── Dockerfile                  # imagem usada no Render (contexto: raiz do repositório)
├── .env.example                # modelo das variáveis de ambiente
└── src/
    ├── main/
    │   ├── resources/application.properties   # porta, banco, JWT, CORS, ETL, SMTP
    │   └── java/com/cti/provedor/
    │       ├── CtiProvedorApplication.java     # main: liga o servidor
    │       ├── controller/   # recebe HTTP, valida o corpo (@Valid) e delega
    │       ├── service/      # regras de negócio, validação, chamada ao Python
    │       ├── repository/   # acesso ao banco (Spring Data JPA)
    │       ├── model/        # entidades JPA e enums de status
    │       ├── dto/          # records de entrada e saída (o JSON da API)
    │       ├── config/       # SecurityConfig: rotas, CORS e BCrypt
    │       └── security/     # JwtService e JwtAuthenticationFilter
    └── test/                 # testes de integração (H2)
```

Cada camada só conhece a de baixo. O controller nunca fala com o repository, e a entidade nunca sai pela API: o que sai é sempre um DTO.

```mermaid
flowchart LR
    F["Front Vue"] -->|"HTTP + JSON<br/>Bearer JWT"| SEC["security/<br/>JwtAuthenticationFilter"]
    SEC --> C["controller/"]
    C -->|"DTO (record)"| S["service/"]
    S --> R["repository/"]
    R --> M["model/<br/>entidades JPA"]
    M --> DB[("PostgreSQL")]
    S -->|"POST /etl<br/>X-ETL-Key"| P["Python FastAPI"]
    C -. "exceções" .-> H["ApiExceptionHandler<br/>{status, message, fields}"]
```

## O caminho de um upload

```mermaid
sequenceDiagram
    participant F as Front (Vue)
    participant C as UploadController
    participant U as UploadService
    participant V as ClienteValidacaoService
    participant DB as PostgreSQL
    participant E as PythonEtlService
    participant P as Python /etl
    F->>C: POST /api/uploads/validadas (JWT)
    C->>C: @Valid UploadRequest (até 10.000 linhas)
    C->>U: receber(pedido, usuário do token)
    U->>U: confere recebidas = linhas + inválidas
    U->>V: validar(linhas)
    V-->>U: válidas + rejeitadas (linha, código, motivos)
    U->>DB: salva upload_lote (PENDENTE)
    U->>U: publica LoteValidadoEvent
    Note over E: só roda depois do COMMIT
    E->>P: GET /saude (espera até 90 s)
    E->>P: POST /etl + X-ETL-Key
    P->>DB: limpa, calcula e grava → PROCESSADO
    alt Python fora do ar ou com erro
        E->>DB: upload_lote = ERRO + mensagem
    end
    C->>DB: relê o lote
    C-->>F: 201 {lote: {status, ...}, rejeitadas: [...]}
```

O envio ao Python usa `@TransactionalEventListener(phase = AFTER_COMMIT)`: se a gravação do lote for desfeita, nada é enviado. A resposta `201` traz o **status real do lote**: `PROCESSADO` quando deu certo e `ERRO` com a mensagem quando o Python não respondeu.

| Código | Quando acontece |
|---|---|
| `201` | Lote criado. Confira `lote.status` (`PROCESSADO` ou `ERRO`) |
| `400` | Corpo inválido (sem linhas, mais de 10.000, contagens que não fecham) |
| `401` | Sem token, token vencido ou adulterado |
| `403` | Conta não aprovada ou perfil sem permissão |
| `422` | Nenhuma linha passou na validação do servidor |

## Boas práticas aplicadas

### Injeção de dependência por construtor

Nenhuma classe usa `@Autowired` em atributo. As dependências chegam pelo construtor e ficam em campos `final`:

```java
@Service
public class ClienteService {
  private final ClienteRepository clientes;
  private final ConsultorRepository consultores;

  public ClienteService(ClienteRepository clientes, ConsultorRepository consultores) {
    this.clientes = clientes;
    this.consultores = consultores;
  }
}
```

Isso deixa claro do que a classe precisa, impede objetos pela metade e facilita os testes.

### DTOs com `record`

**Todos** os arquivos de `dto/` são `record`: imutáveis, sem *getters* escritos à mão e com as validações declaradas nos campos.

```java
public record UploadRequest(
    @NotBlank @Size(max = 255) String arquivoNome,
    @Min(1) @Max(10000) int recebidas,
    @Min(0) int invalidas,
    @Min(0) int comAviso,
    @NotEmpty(message = "Envie ao menos uma linha.") @Size(max = 10000) List<ClienteDTO> linhas) {}
```

As entidades (`model/`) nunca são devolvidas diretamente. `UsuarioResponse`, por exemplo, não tem o campo da senha.

### Tratamento centralizado de erros

O `ApiExceptionHandler` (`@RestControllerAdvice`) converte qualquer exceção em um único formato:

```json
{ "timestamp": "2026-11-28T14:30:00-03:00", "status": 400,
  "message": "Confira os campos obrigatórios e seus formatos.",
  "fields": [ { "field": "email", "message": "<mensagem da anotação @Email>" } ] }
```

Exemplo: um `POST /api/auth/cadastro` com e-mail malformado ou senha com menos de 8 caracteres cai em `@Email` ou `@Size(min = 8)` do `CadastroRequest` e volta `400` com o campo em `fields`.

| Exceção | Status |
|---|---|
| `MethodArgumentNotValidException` (`@Valid`) | 400, com a lista `fields` |
| `IllegalArgumentException`, `ExcelInvalidoException`, `ColunaObrigatoriaException`, JSON malformado | 400 |
| `RecursoNaoEncontradoException` | 404 |
| `ClienteDuplicadoException`, `DataIntegrityViolationException` | 409 |
| `ResponseStatusException` | o status que a regra definiu |
| `Exception` (qualquer outra) | 500 com código de referência; a mensagem técnica não vai para o cliente |

Os erros `401` e `403` do Spring Security também respondem em JSON, configurados no `SecurityConfig`.

## Mapa das classes

### Configuração e segurança

| Classe | O que faz |
|---|---|
| `CtiProvedorApplication` | Método `main`; liga o Spring Boot |
| `config/SecurityConfig` | Rotas públicas e protegidas, sessão `STATELESS`, CORS (`CORS_ORIGIN`), BCrypt e respostas 401/403 em JSON |
| `security/JwtService` | Gera e confere o token HS256 (`JWT_SECRET_BASE64`, emissor e expiração). Guarda `sub` (e-mail), `uid` e `perfil` |
| `security/JwtAuthenticationFilter` | Lê `Authorization: Bearer`, valida o token e confirma no banco que a conta segue `APROVADO` |

### Upload e dashboard (o fluxo principal)

| Classe | O que faz |
|---|---|
| `controller/UploadController` | `POST /api/uploads/validadas`, lista de lotes e registros de um lote. Registra a telemetria |
| `controller/DashboardController` | `GET /api/dashboard?loteId=N` |
| `service/UploadService` | Confere contagens, chama o validador, grava o lote, publica o evento e monta o dashboard a partir de `estatistica_lote` |
| `service/ClienteValidacaoService` | Revalida cada linha (Bean Validation + código repetido + data inexistente ou futura) e padroniza o básico (maiúsculas em código, nível e UF) |
| `service/LoteValidadoEvent` | Evento com as linhas válidas, consumido depois do commit |
| `service/PythonEtlService` | `GET /saude` e `POST /etl` no Python; marca `ERRO` no lote quando falha |
| `dto/UploadRequest`, `dto/ClienteDTO` | JSON de entrada; `ClienteDTO` concentra as regras de cada campo |
| `dto/UploadResultado`, `dto/UploadLoteResponse` | JSON de saída: o lote e as linhas rejeitadas |
| `model/UploadLote`, `model/EstatisticaLote` + repositories | Tabelas `upload_lote` e `estatistica_lote` |

### Autenticação e contas

| Classe | O que faz |
|---|---|
| `controller/AuthController` + `service/AuthService` | Cadastro, login, `me`, logout, recuperação e troca de senha |
| `controller/CadastroAdminController` + `service/CadastroAdminService` | O administrador lista e aprova, recusa ou bloqueia contas |
| `model/Usuario`, `Perfil`, `StatusCadastro` + `UsuarioRepository` | Tabela `usuarios` |
| `dto/LoginRequest`, `LoginResponse`, `CadastroRequest`, `UsuarioResponse`... | Formatos de entrada e saída, sem a senha |

### Gestão comercial (CRUD)

| Classe | O que faz |
|---|---|
| `ClienteController`, `ConsultorController`, `ServicoController`, `ContratoController`, `InsightController` | CRUD em `/api/v1/...`, com paginação |
| Services e repositories correspondentes | Regras (código único, consultor existente) e acesso ao banco |
| `DominioController` | Listas de valores aceitos (níveis, status) para os formulários |
| `TelemetriaController` + `TelemetriaService` | Auditoria dos uploads (somente ADMIN) |

### Apoio e legado

| Classe | O que faz |
|---|---|
| `controller/ApiExceptionHandler` + `dto/ApiError` | Tratamento centralizado de erros |
| `controller/HealthController` | `GET /api/health`, sem banco e sem login |
| `service/Paginacao`, `dto/PaginaResposta` | Paginação padronizada |
| `ImportController`, `ImportService`, `ImportProcessingService`, `PythonAnalysisService`, `AnaliseService`... | Fluxo antigo: upload multipart em `POST /api/v1/imports`, que executa `python/analyze.py` como processo. Mantido por compatibilidade |

## Endpoints

Rotas marcadas como **Logado** ou **ADMIN** exigem `Authorization: Bearer <token>`.

| Método | Rota | Acesso | Para quê |
|---|---|---|---|
| `GET` | `/api/health` · `/actuator/health` | Público | A API está no ar? |
| `POST` | `/api/auth/cadastro` (ou `/register`) | Público | Cria conta `USER` (nasce `PENDENTE` se a aprovação estiver ligada) |
| `POST` | `/api/auth/login` | Público | Devolve `{token, tipo: "Bearer", expiraEmSegundos, usuario}` |
| `POST` | `/api/auth/recuperar-senha` | Público | Envia o link de redefinição (resposta genérica) |
| `POST` | `/api/auth/redefinir-senha` | Público | Troca a senha com o token do link |
| `GET` | `/api/auth/me` | Logado | Dados do usuário do token |
| `POST` | `/api/auth/alterar-senha` | Logado | Troca a senha informando a atual |
| `POST` | `/api/auth/logout` | Logado | Encerra a sessão (o cliente descarta o token) |
| `POST` | `/api/uploads/validadas` | Logado | Revalida as linhas e encaminha ao Python |
| `GET` | `/api/uploads` | Logado | Últimos 50 lotes |
| `GET` | `/api/uploads/{id}` | Logado | Um lote |
| `GET` | `/api/uploads/{id}/registros` | Logado | Clientes e contratos gravados pelo lote |
| `GET` | `/api/dashboard?loteId=N` | Logado | JSON de estatísticas (sem `loteId`: último lote processado) |
| `GET` | `/api/admin/cadastros?status=&pagina=` | ADMIN | Lista contas por situação |
| `PATCH` | `/api/admin/cadastros/{id}` | ADMIN | `{"decisao": "APROVADO"}`, `"RECUSADO"` ou `"BLOQUEADO"` |
| `GET` | `/api/admin/telemetrias` | ADMIN | Auditoria dos uploads |
| `GET` | `/api/v1/clientes`, `/consultores`, `/servicos`, `/contratos`, `/insights` | Logado | Leitura da gestão comercial |
| `POST` `PUT` `DELETE` | `/api/v1/consultores`, `/servicos`, `/contratos`, `/insights` | ADMIN | Escrita da gestão comercial |
| `POST` `PUT` `DELETE` | `/api/v1/clientes` | Logado | Escrita de clientes |
| `POST` | `/api/v1/imports` | Logado | Legado: upload multipart do `.xlsx` |

## Configurar e rodar

**Pré-requisitos:** JDK 25 e um PostgreSQL com as tabelas de [`database/schema.sql`](../database/schema.sql). Com `DDL_AUTO=update` (padrão), o Hibernate também cria as tabelas que faltarem.

O Spring lê **variáveis de ambiente** (não lê o arquivo `.env` sozinho). Veja todas em [`.env.example`](.env.example).

| Variável | Exemplo | Para quê |
|---|---|---|
| `DATABASE_URL` | `jdbc:postgresql://localhost:5432/cti_insights` | Banco (Azure/Neon: acrescente `?sslmode=require`) |
| `DATABASE_USER`, `DATABASE_PASSWORD` | `cti` / `...` | Credenciais do banco |
| `JWT_SECRET_BASE64` | 32 bytes aleatórios em Base64 | Assina o token. Sem ela, a API não sobe |
| `JWT_EXPIRATION_SECONDS` | `1800` | Validade do token |
| `CORS_ORIGIN` | `http://localhost:5173` | Origens do front autorizadas (separe várias por vírgula) |
| `ETL_URL` | `http://localhost:8000/etl` | Endereço do Python |
| `ETL_API_KEY` | `...` | Mesma chave do Python (`X-ETL-Key`) |
| `CADASTRO_REQUER_APROVACAO` | `true` | `false` libera o login logo após o cadastro (testes) |
| `SMTP_HOST`, `SMTP_USERNAME`... | — | Opcional: e-mail de recuperação de senha |

> **Neon:** o painel mostra `postgresql://USUARIO:SENHA@HOST/BANCO?sslmode=require&channel_binding=require`. O Java usa JDBC: coloque `jdbc:postgresql://HOST/BANCO?sslmode=require` em `DATABASE_URL` e usuário e senha nas variáveis próprias. O `channel_binding` não é necessário.

```powershell
# Gerar o segredo do JWT (PowerShell)
$bytes = New-Object byte[] 32; [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
$env:JWT_SECRET_BASE64 = [Convert]::ToBase64String($bytes)

cd backend
$env:DATABASE_URL = 'jdbc:postgresql://localhost:5432/cti_insights'
$env:DATABASE_USER = 'cti'; $env:DATABASE_PASSWORD = '...'
$env:ETL_API_KEY = 'a-mesma-chave-do-python'
.\mvnw.cmd spring-boot:run          # Linux/macOS: ./mvnw spring-boot:run
```

Espere `Started CtiProvedorApplication` e teste:

```powershell
curl http://localhost:8080/api/health        # {"status":"ok"}
```

Ligue o Python **antes** de enviar uma planilha (`uvicorn api:app --port 8000` em `analytics-python/`). Se ele estiver desligado, o lote fica `ERRO` com a mensagem "Não foi possível falar com o serviço Python".

**Primeiro administrador:** não há admin criado automaticamente nem senha padrão. Cadastre-se pelo site e promova a conta no banco:

```sql
UPDATE usuarios SET perfil = 'ADMIN', status_cadastro = 'APROVADO' WHERE email = 'seu-email@exemplo.com';
```

## Deploy

O Render usa o blueprint [`render.yaml`](../render.yaml): serviço `cti-insights-api`, Docker com [`backend/Dockerfile`](Dockerfile) (build com Maven + JDK 25, execução com JRE 25) e health check em `/actuator/health`. No painel, preencha `DATABASE_URL`, `DATABASE_USER`, `DATABASE_PASSWORD` e `ETL_URL` (`https://<serviço-python>.onrender.com/etl`). `JWT_SECRET_BASE64` e `ETL_API_KEY` são gerados pelo próprio Render, e a chave é compartilhada com o serviço Python.

O plano gratuito tem 512 MB, por isso o blueprint limita o heap da JVM, as threads do Tomcat e o pool de conexões. A porta vem de `PORT`, que a plataforma define.

Para gerar o JAR fora do Docker:

```powershell
.\mvnw.cmd clean package -DskipTests      # target/cti-insights-api-0.1.0.jar
java -jar target/cti-insights-api-0.1.0.jar
```

> **Azure PostgreSQL:** libere no firewall do servidor os IPs de saída do Render, para o Java e para o Python.

## Testes

```powershell
.\mvnw.cmd test
```

Os testes de integração em `src/test/java` sobem a aplicação com H2 em memória e cobrem: login e importação, aprovação de cadastros, troca e recuperação de senha, gestão comercial, carteira anual, upload com ETL e o pipeline completo. Para testar a API publicada, use `python testes/testar_tudo.py` na raiz do repositório.

[⬆ Voltar ao topo](#cti-insights--back-end)
