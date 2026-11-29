"""Funções compartilhadas pelos scripts do estimar-tokens (Copilot no VS Code): preços, configuração e registros."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PASTA_COPILOT = Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot")
PASTA_USUARIO = PASTA_COPILOT / "estimar-tokens"
CONFIG = PASTA_USUARIO / "config.json"
SESSOES = PASTA_USUARIO / "sessoes"
MODELO_PADRAO = "claude-sonnet-4-6"
AVISO = (
    "Valores pela tabela de preços do Copilot em references/precos.json (1 AI Credit = US$ 0,01). "
    "É uma estimativa: o valor cobrado está no painel de uso do GitHub."
)


# --- configuração -----------------------------------------------------------

def ler_config():
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_config(**valores):
    c = ler_config()
    c.update({k: v for k, v in valores.items() if v is not None})
    PASTA_USUARIO.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    return c


def cobranca():
    """'creditos' (usage-based, padrão) ou 'premium' (plano anual legado)."""
    return "premium" if ler_config().get("cobranca") == "premium" else "creditos"


def modelo_config():
    return ler_config().get("modelo") or MODELO_PADRAO


# --- preços -----------------------------------------------------------------

def normalizar(modelo):
    """'Claude Sonnet 4.6' e 'claude-sonnet-4.6' viram 'claude-sonnet-4-6'."""
    return re.sub(r"[^a-z0-9+]+", "-", (modelo or "").lower()).strip("-")


def carregar_precos():
    """Tabela padrão, completada por ~/.copilot/estimar-tokens/precos.json se existir."""
    precos = json.loads((AQUI.parent / "references" / "precos.json").read_text(encoding="utf-8"))
    extra = PASTA_USUARIO / "precos.json"
    if extra.exists():
        outro = json.loads(extra.read_text(encoding="utf-8"))
        for m, v in outro.get("modelos", {}).items():
            precos["modelos"].setdefault(normalizar(m), {}).update(v)
        for k, v in outro.items():
            if k != "modelos":
                precos[k] = v
    precos["modelos"] = {normalizar(m): v for m, v in precos["modelos"].items()}
    return precos


def preco_modelo(precos, modelo):
    """Preço do modelo; aceita sufixos (claude-haiku-4-5-20251001, gpt-5-3-codex-preview)."""
    tabela = precos["modelos"]
    m = normalizar(modelo)
    if m in tabela:
        return tabela[m]
    candidatos = [k for k in tabela if m.startswith(k)]
    return tabela[max(candidatos, key=len)] if candidatos else None


def custo_usd(precos, modelo, entrada=0, escrita=0, leitura=0, saida=0):
    p = preco_modelo(precos, modelo)
    if not p or "entrada" not in p:
        return None
    escrita_preco = p.get("escrita_cache", p["entrada"] * precos.get("multiplicador_escrita_cache", 1.25))
    return (
        entrada * p["entrada"]
        + escrita * escrita_preco
        + leitura * p.get("leitura_cache", p["entrada"])
        + saida * p["saida"]
    ) / 1_000_000


def creditos(precos, valor_usd):
    return None if valor_usd is None else valor_usd / precos.get("credito_usd", 0.01)


def multiplicador(precos, modelo):
    p = preco_modelo(precos, modelo)
    return p.get("multiplicador") if p else None


# --- registros da sessão ----------------------------------------------------

def nome_seguro(sid):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(sid))


def arquivo_sessao(sid):
    return SESSOES / f"{nome_seguro(sid)}.json"


def ler_sessao(sid):
    try:
        return json.loads(arquivo_sessao(sid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def gravar_sessao(sid, dados):
    SESSOES.mkdir(parents=True, exist_ok=True)
    destino = arquivo_sessao(sid)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(destino)


def sessao_atual():
    """A sessão registrada mais recentemente pelos hooks."""
    arquivos = sorted(SESSOES.glob("*.json"), key=lambda p: p.stat().st_mtime) if SESSOES.exists() else []
    return arquivos[-1].stem if arquivos else None


def agora_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def iso_de(ts):
    """Timestamp ISO 8601 ou Unix em ms/s → 'AAAA-MM-DDTHH:MM:SS' em UTC, ou None."""
    if ts is None or ts == "":
        return None
    if isinstance(ts, (int, float)):
        segundos = ts / 1000 if ts > 1e11 else ts
        return datetime.fromtimestamp(segundos, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


# --- uso de tokens no transcript --------------------------------------------
# O formato do transcript do Copilot não é API estável. A leitura procura, em cada
# linha JSON, o primeiro objeto com contagem de tokens de entrada e de saída,
# nos nomes usados pela Anthropic, pela OpenAI e pelo próprio Copilot.

ENTRADA = ("input_tokens", "inputTokens", "prompt_tokens", "promptTokens")
SAIDA = ("output_tokens", "outputTokens", "completion_tokens", "completionTokens")
LEITURA = ("cache_read_input_tokens", "cacheReadTokens", "cacheReadInputTokens", "cached_tokens", "cachedTokens")
ESCRITA = ("cache_creation_input_tokens", "cacheWriteTokens", "cacheCreationInputTokens")


def _primeiro(d, nomes):
    for n in nomes:
        v = d.get(n)
        if isinstance(v, (int, float)):
            return int(v)
    return None


def _achar_uso(obj, modelo=None, ident=None):
    if isinstance(obj, dict):
        modelo = obj.get("model") or obj.get("modelId") or modelo
        ident = obj.get("id") or obj.get("requestId") or ident
        e, s = _primeiro(obj, ENTRADA), _primeiro(obj, SAIDA)
        if e is not None and s is not None:
            detalhes = obj.get("prompt_tokens_details") or obj.get("input_tokens_details") or {}
            leitura = _primeiro(obj, LEITURA) or (_primeiro(detalhes, LEITURA) if isinstance(detalhes, dict) else None) or 0
            escrita = _primeiro(obj, ESCRITA) or 0
            # Na OpenAI, prompt_tokens já inclui os tokens lidos do cache.
            if any(n in obj for n in ("prompt_tokens", "promptTokens")):
                e = max(e - leitura, 0)
            return {"entrada": e, "escrita": escrita, "leitura": leitura, "saida": s}, modelo, ident
        for v in obj.values():
            achado = _achar_uso(v, modelo, ident)
            if achado:
                return achado
    elif isinstance(obj, list):
        for v in obj:
            achado = _achar_uso(v, modelo, ident)
            if achado:
                return achado
    return None


def usos_do_transcript(arquivo, desde=None):
    """Lista de {modelo, uso} das respostas do transcript, sem repetir o mesmo id."""
    vistos = {}
    sem_id = []
    try:
        f = open(arquivo, encoding="utf-8", errors="replace")
    except OSError:
        return []
    with f:
        for linha in f:
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            if desde and isinstance(d, dict):
                ts = iso_de(d.get("timestamp") or d.get("time") or d.get("createdAt"))
                if ts and ts < desde:
                    continue
            achado = _achar_uso(d)
            if not achado:
                continue
            uso, modelo, ident = achado
            item = {"modelo": modelo, "uso": uso}
            if ident:
                vistos[ident] = item
            else:
                sem_id.append(item)
    return list(vistos.values()) + sem_id


# --- formatação -------------------------------------------------------------

def _br(texto):
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def usd(v):
    return "—" if v is None else _br(f"US$ {v:,.2f}")


def cred(v):
    return "—" if v is None else _br(f"{v:,.1f}") + " créditos"


def num(v):
    return "—" if v is None else _br(f"{v:,.2f}").rstrip("0").rstrip(",")


def mil(n):
    return _br(f"{n / 1000:,.1f} mil")
