#!/usr/bin/env python3
"""Modo estimativa no Copilot do VS Code: com ele ligado, todo pedido tem estimativa antes e relatório estimado x realizado no fim.

    modo.py on | off | status [--sessao ID]   # liga, desliga ou mostra o modo da sessão
    modo.py config [on|off] [--cobranca creditos|premium] [--plano pro|pro+|max] [--modelo ID]
    modo.py hook-inicio                       # hook sessionStart: aplica a configuração e injeta as instruções
    modo.py hook-pedido                       # hook userPromptSubmitted: troca o modo com /estimar-tokens on|off e abre o pedido
    modo.py hook-parar                        # hook agentStop: guarda o transcript e cobra o relatório uma vez

No Copilot, a saída do hook userPromptSubmitted é descartada: as instruções entram
uma vez, no sessionStart, e o agentStop cobra o relatório se ele faltou.
Tudo fica em ~/.copilot/estimar-tokens/ (ou $COPILOT_HOME/estimar-tokens/):
config.json para as sessões novas e sessoes/<sessão>.json para cada sessão.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
COMANDO = re.compile(r"\s*/estimar-tokens(?::estimar-tokens)?\s+(on|off)\s*$", re.IGNORECASE)


def ligado(sid):
    return bool(sid) and comum.ler_sessao(sid).get("modo") == "on"


def ligar(sid, on):
    s = comum.ler_sessao(sid)
    s["modo"] = "on" if on else "off"
    comum.gravar_sessao(sid, s)


def inicia_ligado():
    return comum.ler_config().get("iniciar") == "on"


def estado(sid):
    if ligado(sid):
        return "Modo estimativa ligado nesta sessão: todo pedido tem estimativa antes e relatório estimado x realizado no fim. Desligue com `/estimar-tokens off`."
    return "Modo estimativa desligado nesta sessão. Ligue com `/estimar-tokens on`."


def instrucoes(sid):
    unidade = "premium requests (prompts × multiplicador do modelo)" if comum.cobranca() == "premium" else "AI Credits (tokens × preço do modelo)"
    return (
        f"[estimar-tokens] Modo estimativa ligado nesta sessão ({sid}); a cobrança configurada é em {unidade}. "
        "Em TODO pedido do usuário: antes de agir, estime e registre com "
        f'`python3 "{SCRIPTS}/estimar.py" --registrar {sid} --titulo "<pedido>" --etapa "descrição|chamadas|tokens novos em mil"` '
        f'e avise o custo numa linha; veja o saldo com `python3 "{SCRIPTS}/saldo.py"`. '
        f'Ao terminar, mostre o estimado x realizado com `python3 "{SCRIPTS}/comparar.py" --sessao {sid}`. '
        "Siga a skill estimar-tokens. O usuário desliga com `/estimar-tokens off`."
    )


def ler_pedido(sid):
    return comum.ler_sessao(sid).get("pedido")


def gravar_pedido(sid, pedido):
    s = comum.ler_sessao(sid)
    s["pedido"] = pedido
    comum.gravar_sessao(sid, s)


def entrada_hook():
    try:
        d = json.loads(sys.stdin.read() or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def sessao_do_hook(d):
    """O Copilot manda sessionId; o formato compatível com o VS Code, session_id."""
    return d.get("sessionId") or d.get("session_id")


def aplicar_config(sid):
    """Sessão sem modo gravado começa conforme a configuração (modo.py config)."""
    if "modo" not in comum.ler_sessao(sid):
        ligar(sid, inicia_ligado())


def responder(obj=None):
    """O Copilot espera um único objeto JSON no stdout; sem nada a dizer, não imprime nada."""
    if obj:
        print(json.dumps(obj, ensure_ascii=False))


def hook_inicio():
    sid = sessao_do_hook(entrada_hook())
    if not sid:
        return
    aplicar_config(sid)
    if ligado(sid):
        responder({"additionalContext": instrucoes(sid)})


def hook_pedido():
    d = entrada_hook()
    sid = sessao_do_hook(d)
    if not sid:
        return
    prompt = d.get("prompt") or ""
    m = COMANDO.match(prompt)
    if m:
        ligar(sid, m.group(1).lower() == "on")
        return
    aplicar_config(sid)
    if not ligado(sid):
        return
    s = comum.ler_sessao(sid)
    s["pedido"] = {"inicio": comum.iso_de(d.get("timestamp")) or comum.agora_iso(), "pedido": prompt.strip()[:200]}
    s["prompts"] = s.get("prompts", 0) + 1
    comum.gravar_sessao(sid, s)


def hook_parar():
    d = entrada_hook()
    sid = sessao_do_hook(d)
    if not sid:
        return
    transcript = d.get("transcriptPath") or d.get("transcript_path")
    if not ligado(sid):
        return
    s = comum.ler_sessao(sid)
    if transcript:
        s["transcript"] = transcript
    pedido = s.get("pedido")
    if d.get("stop_hook_active") or d.get("stopHookActive") or not pedido or pedido.get("relatado") or pedido.get("cobrado"):
        comum.gravar_sessao(sid, s)
        return
    pedido["cobrado"] = True
    comum.gravar_sessao(sid, s)
    responder({
        "decision": "block",
        "reason": "[estimar-tokens] Modo estimativa ligado: antes de encerrar, rode "
        f'`python3 "{SCRIPTS}/comparar.py" --sessao {sid}` e mostre ao usuário o estimado x realizado deste pedido.',
    })


def valor_opcao(args, nome):
    if nome in args[:-1]:
        return args[args.index(nome) + 1]
    return None


def main():
    args = sys.argv[1:] or ["status"]
    acao = args[0]
    if acao in ("on", "off", "status"):
        sid = valor_opcao(args, "--sessao") or comum.sessao_atual()
        if not sid:
            sys.exit("Sessão não identificada. Use --sessao <id>.")
        if acao != "status":
            ligar(sid, acao == "on")
        print(estado(sid))
    elif acao == "config":
        iniciar = args[1] if len(args) > 1 and not args[1].startswith("--") else None
        cob, plano, modelo = (valor_opcao(args, n) for n in ("--cobranca", "--plano", "--modelo"))
        if iniciar not in (None, "on", "off") or cob not in (None, "creditos", "premium"):
            sys.exit("Use: modo.py config [on|off] [--cobranca creditos|premium] [--plano pro|pro+|max] [--modelo ID]")
        c = comum.gravar_config(iniciar=iniciar, cobranca=cob, plano=plano and plano.lower(), modelo=modelo)
        print(
            f"Novas sessões começam com o modo estimativa {'ligado' if c.get('iniciar') == 'on' else 'desligado'}. "
            f"Cobrança: {'premium requests' if c.get('cobranca') == 'premium' else 'AI Credits'}. "
            f"Plano: {c.get('plano') or 'não informado'}. Modelo: {c.get('modelo') or comum.MODELO_PADRAO + ' (padrão)'}."
        )
    elif acao == "hook-inicio":
        hook_inicio()
    elif acao == "hook-pedido":
        hook_pedido()
    elif acao == "hook-parar":
        hook_parar()
    else:
        sys.exit("Use: modo.py on | off | status [--sessao ID] | config [...]")


if __name__ == "__main__":
    main()
