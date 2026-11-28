"""Teste automático depois do deploy (Parte 5 do TESTES-POS-DEPLOY).

Uso (numa linha só):
  python testes/testar_tudo.py --back URL_JAVA --python URL_PYTHON --email SEU_ADMIN_EMAIL --senha SUA_SENHA --chave SEU_ETL_KEY
  Acrescente --gravar para testar também a gravação (grava TESTE001 no banco).

Sem --senha ou --chave o script pergunta sem mostrar o que você digita (melhor: não fica no histórico).
Sem --email, roda só os testes que não precisam de login.
Nada aqui imprime senha, token ou chave. Só usa a biblioteca padrão do Python.
"""
import argparse
import getpass
import json
import sys
import urllib.error
import urllib.request

TIMEOUT = 120  # Render free "dorme": a primeira chamada pode levar ~1 min.

LINHAS_TESTAR = [
    {"codigoCliente": "CTI001", "nomeCliente": "Metalúrgica Horizonte", "consultor": "Ana Souza",
     "segmento": "IND.", "nivelCliente": "A", "faturamentoAnual": 1850000,
     "servicosContratados": "Internet Dedicada;Firewall", "dataContratacao": "2025-01-15",
     "cidade": "Campinas", "uf": "SP"},
    {"codigoCliente": "CTI002", "nomeCliente": "Mercado Central", "consultor": "carlos lima",
     "segmento": "Comercio", "nivelCliente": "B", "faturamentoAnual": 420000,
     "servicosContratados": "Backup;Firewall", "dataContratacao": "2025-01-30",
     "cidade": "Hortolândia", "uf": "SP"},
]

resultados = []


def chamar(metodo, url, corpo=None, cabecalhos=None, bruto=None):
    """Faz a requisição e devolve (status, texto). Erros HTTP também viram (status, texto)."""
    dados = bruto.encode() if bruto is not None else (json.dumps(corpo).encode() if corpo is not None else None)
    req = urllib.request.Request(url, data=dados, method=metodo)
    if dados is not None:
        req.add_header("Content-Type", "application/json")
    for nome, valor in (cabecalhos or {}).items():
        req.add_header(nome, valor)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read().decode("utf-8", "replace")
    except Exception as erro:  # rede, timeout, DNS
        return 0, f"{erro.__class__.__name__}: {erro}"


def json_ou_vazio(texto):
    try:
        return json.loads(texto)
    except ValueError:
        return {}


def conferir(codigo, descricao, passou, detalhe=""):
    resultados.append(passou)
    marca = "OK   " if passou else "FALHA"
    print(f"[{marca}] {codigo} {descricao}" + (f"  ({detalhe})" if detalhe else ""))


def testar_python(base, chave):
    print("\n== Parte 1 · Python ==")
    st, txt = chamar("GET", base + "/saude")
    conferir("1.1", "/saude responde {\"status\":\"ok\"}", st == 200 and json_ou_vazio(txt).get("status") == "ok", f"HTTP {st}")

    st_docs, _ = chamar("GET", base + "/docs")
    st_redoc, _ = chamar("GET", base + "/redoc")
    st_api, txt_api = chamar("GET", base + "/openapi.json")
    rotas = set(json_ou_vazio(txt_api).get("paths", {}))
    conferir("1.2", "/docs, /redoc e /openapi.json com /saude, /etl e /testar",
             st_docs == 200 and st_redoc == 200 and {"/saude", "/etl", "/testar"} <= rotas,
             f"docs {st_docs}, redoc {st_redoc}, openapi {st_api}")

    st, txt = chamar("POST", base + "/testar", LINHAS_TESTAR)
    conferir("1.4", "POST /testar limpa sem gravar (\"IND.\"→\"Indústria\", \"carlos lima\"→\"Carlos Lima\")",
             st == 200 and "Indústria" in txt and "Carlos Lima" in txt, f"HTTP {st}")

    st, _ = chamar("POST", base + "/testar", bruto=json.dumps(LINHAS_TESTAR)[:-1])
    conferir("1.5", "JSON quebrado é recusado com 422", st == 422, f"HTTP {st}")

    st, _ = chamar("POST", base + "/etl", {"arquivoNome": "teste.xlsx", "linhas": []})
    conferir("1.6", "/etl sem chave é recusado com 401", st == 401, f"HTTP {st}")

    if chave:
        st, _ = chamar("GET", base + "/lotes", cabecalhos={"X-ETL-Key": chave})
        conferir("1.7", "/lotes com a chave certa responde 200 (Python lê o banco)", st == 200, f"HTTP {st}")


def testar_java(base, email, senha, gravar):
    print("\n== Parte 2 · Java ==")
    st, txt = chamar("GET", base + "/api/health")
    conferir("2.1", "/api/health responde {\"status\":\"ok\"}", st == 200 and json_ou_vazio(txt).get("status") == "ok", f"HTTP {st}")

    st, _ = chamar("GET", base + "/api/auth/me")
    conferir("2.2", "/api/auth/me sem login é recusado (401/403)", st in (401, 403), f"HTTP {st}")

    vazio = {"arquivoNome": "x.xlsx", "linhas": []}
    st, _ = chamar("POST", base + "/api/uploads/validadas", vazio)
    conferir("2.5", "upload sem token é recusado (401/403)", st in (401, 403), f"HTTP {st}")

    st, txt = chamar("POST", base + "/api/auth/login", {"email": "ninguem@exemplo.invalid", "senha": "senha-errada-123"})
    conferir("2.7", "senha errada dá 401 e não devolve token", st == 401 and "token" not in json_ou_vazio(txt), f"HTTP {st}")

    if not email:
        print("      (sem --email: pulei 2.3, 2.4, 2.6 e a gravação)")
        return

    st, txt = chamar("POST", base + "/api/auth/login", {"email": email, "senha": senha})
    login = json_ou_vazio(txt)
    token = login.get("token")
    conferir("2.3", "login do admin devolve token, tipo, expiraEmSegundos e usuario",
             st == 200 and token and all(k in login for k in ("tipo", "expiraEmSegundos", "usuario")), f"HTTP {st}")
    if not token:
        print("      (sem token: pulei 2.4, 2.6 e a gravação)")
        return
    auth = {"Authorization": "Bearer " + token}

    st, txt = chamar("GET", base + "/api/auth/me", cabecalhos=auth)
    def chaves(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                yield k.lower()
                yield from chaves(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from chaves(v)
    campos_senha = {"senha", "password", "senhahash", "passwordhash"} & set(chaves(json_ou_vazio(txt)))
    conferir("2.4", "/api/auth/me com token responde 200 sem a senha",
             st == 200 and not campos_senha, f"HTTP {st}")

    st, _ = chamar("POST", base + "/api/uploads/validadas", vazio, cabecalhos=auth)
    conferir("2.6", "upload vazio com token é recusado com 400", st == 400, f"HTTP {st}")

    if gravar:
        print("\n== Gravação (Java → Python → banco) ==")
        base_linha = {"consultor": "Teste Automatico", "segmento": "Indústria", "faturamentoAnual": 1000,
                      "servicosContratados": "Backup", "dataContratacao": "2025-01-01", "cidade": "Campinas", "uf": "SP"}
        pedido = {"arquivoNome": "testar_tudo.xlsx", "recebidas": 2, "invalidas": 0, "comAviso": 0, "linhas": [
            {**base_linha, "linha": 2, "codigoCliente": "TESTE001", "nomeCliente": "Cliente Teste 1", "nivelCliente": "A"},
            {**base_linha, "linha": 3, "codigoCliente": "TESTE002", "nomeCliente": "Cliente Teste 2", "nivelCliente": "X"},
        ]}
        st, txt = chamar("POST", base + "/api/uploads/validadas", pedido, cabecalhos=auth)
        res = json_ou_vazio(txt)
        lote = res.get("lote") or {}
        rejeitadas = res.get("rejeitadas") or []
        conferir("4.G", "upload de teste 201, 1 linha válida e 1 rejeitada (nível \"X\")",
                 st == 201 and lote.get("linhasValidas") == 1 and len(rejeitadas) == 1,
                 f"HTTP {st}, status {lote.get('status')}, válidas {lote.get('linhasValidas')}, rejeitadas {len(rejeitadas)}")
        conferir("4.P", "o Python processou o lote (status PROCESSADO)", lote.get("status") == "PROCESSADO",
                 lote.get("mensagem") or "")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Testes depois do deploy do CTI Insights.")
    p.add_argument("--back", required=True, help="URL do Java, ex.: https://cti-api.onrender.com")
    p.add_argument("--python", required=True, help="URL do Python, ex.: https://cti-python.onrender.com")
    p.add_argument("--email", help="e-mail do admin (sem ele, só testes sem login)")
    p.add_argument("--senha", help="senha do admin (se faltar, o script pergunta)")
    p.add_argument("--chave", help="ETL_API_KEY (se faltar, o script pergunta; Enter pula)")
    p.add_argument("--gravar", action="store_true", help="grava TESTE001 no banco para testar o fluxo completo")
    a = p.parse_args()

    senha = a.senha or (getpass.getpass("Senha do admin: ") if a.email else None)
    chave = a.chave if a.chave is not None else getpass.getpass("ETL_API_KEY (Enter para pular): ").strip() or None

    print("Primeira chamada pode demorar ~1 min se o Render estiver dormindo...")
    testar_python(a.python.rstrip("/"), chave)
    testar_java(a.back.rstrip("/"), a.email, senha, a.gravar)

    ok = sum(resultados)
    falhas = len(resultados) - ok
    print(f"\nResumo: {ok} OK, {falhas} FALHA")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
