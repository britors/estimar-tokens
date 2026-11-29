#!/usr/bin/env python3
"""Relatório estimado x realizado do pedido atual de uma sessão do Copilot, com exportação em Markdown.

O pedido é aberto pelo hook userPromptSubmitted (modo.py) e a estimativa é gravada
por `estimar.py --registrar <sessão>`. O realizado em tokens vem do transcript da
sessão, desde o início do pedido; em premium requests, um prompt vezes o multiplicador.

    comparar.py --sessao <id> [--transcript <arquivo>] [--md relatorio.md]
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402
import custo_real  # noqa: E402
import modo  # noqa: E402


def diferenca(estimado, real, fmt):
    if estimado is None or real is None:
        return "—"
    if not estimado:
        return fmt(real - estimado)
    return f"{fmt(real - estimado)} ({(real - estimado) / estimado:+.0%})"


def sinal(fmt):
    return lambda v: ("+" if v >= 0 else "−") + fmt(abs(v))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sessao", help="ID da sessão (padrão: a atual)")
    ap.add_argument("--transcript", help="arquivo de transcript (padrão: o que o hook gravou)")
    ap.add_argument("--md", help="grava o relatório neste arquivo Markdown")
    a = ap.parse_args()

    sid = a.sessao or comum.sessao_atual()
    pedido = modo.ler_pedido(sid) if sid else None
    if not pedido:
        sys.exit("Nenhum pedido aberto nesta sessão. Ligue o modo com `/estimar-tokens on`.")
    est = pedido.get("estimativa") or {}
    modelo = est.get("modelo") or comum.modelo_config()
    transcript = a.transcript or comum.ler_sessao(sid).get("transcript")

    precos = comum.carregar_precos()
    por_modelo = custo_real.somar(transcript, pedido["inicio"], modelo)
    real_chamadas = sum(c["chamadas"] for c in por_modelo.values()) if por_modelo else None
    real_tokens = sum(c[k] for c in por_modelo.values() for k in custo_real.CAMPOS) if por_modelo else None
    real_usd = custo_real.total_usd(precos, por_modelo) if por_modelo else None
    mult = comum.multiplicador(precos, modelo)
    real_premium = None if mult is None else mult  # o pedido é um prompt

    inicio = datetime.strptime(pedido["inicio"], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone()
    linhas = [
        f"# Estimado x realizado: {est.get('titulo') or pedido.get('pedido') or 'pedido'}",
        "",
        f"- Sessão: `{sid}`",
        f"- Modelo: `{modelo}`",
        f"- Pedido desde: {inicio.strftime('%d/%m/%Y %H:%M')}",
        "",
        "| | Estimado | Realizado | Diferença |",
        "| --- | ---: | ---: | ---: |",
        f"| Chamadas | {est.get('chamadas', '—')} | {real_chamadas if real_chamadas is not None else '—'} | "
        f"{diferenca(est.get('chamadas'), real_chamadas, lambda v: f'{v:+d}')} |",
        f"| Tokens processados | {comum.mil(est['tokens']) if est else '—'} | {comum.mil(real_tokens) if real_tokens is not None else '—'} | "
        f"{diferenca(est.get('tokens'), real_tokens, sinal(comum.mil))} |",
        f"| AI Credits | {comum.cred(est.get('creditos'))} | {comum.cred(comum.creditos(precos, real_usd))} | "
        f"{diferenca(est.get('creditos'), comum.creditos(precos, real_usd), sinal(comum.cred))} |",
        f"| US$ | {comum.usd(est.get('usd'))} | {comum.usd(real_usd)} | {diferenca(est.get('usd'), real_usd, sinal(comum.usd))} |",
        f"| Premium requests | {comum.num(est.get('premium'))} | {comum.num(real_premium)} | "
        f"{diferenca(est.get('premium'), real_premium, sinal(comum.num))} |",
        "",
    ]
    if not est:
        linhas.append("Este pedido não teve estimativa registrada (`estimar.py --registrar`).")
    if not transcript:
        linhas.append("Sem transcript ainda: o hook agentStop grava o caminho no fim da primeira resposta da sessão.")
    elif not por_modelo:
        linhas.append("O transcript não trouxe contagem de tokens: o realizado em AI Credits fica em branco. Veja o painel de uso do GitHub.")
    linhas += ["Premium requests realizados = 1 prompt × multiplicador (o pedido de relatório do agentStop pode contar mais um).", "", comum.AVISO]
    texto = "\n".join(linhas) + "\n"
    print(texto)
    if a.md:
        Path(a.md).write_text(texto, encoding="utf-8")
        print(f"Gravado em {a.md}")
    pedido["relatado"] = True
    modo.gravar_pedido(sid, pedido)


if __name__ == "__main__":
    main()
