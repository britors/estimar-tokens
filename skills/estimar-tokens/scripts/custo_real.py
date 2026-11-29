#!/usr/bin/env python3
"""Custo real de uma sessão do Copilot (tokens, AI Credits e premium requests), com exportação em Markdown.

Os tokens vêm do transcript que o hook agentStop informa (transcriptPath). O formato
desse arquivo não é API estável do Copilot: se ele não trouxer contagem de tokens,
o relatório diz isso e mostra só os premium requests, contados pelos prompts.

    custo_real.py                         # sessão atual, inteira
    custo_real.py --ultimos-min 30        # só os últimos 30 minutos
    custo_real.py --desde "2026-11-10 09:00" --md custo.md
    custo_real.py --sessao <id> | --transcript <arquivo>
"""

import argparse
import collections
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402

CAMPOS = ("entrada", "escrita", "leitura", "saida")


def somar(transcript, desde=None, modelo_padrao=None):
    """Uso por modelo: {modelo: Counter(entrada, escrita, leitura, saida, chamadas)}."""
    por_modelo = collections.defaultdict(collections.Counter)
    if not transcript:
        return por_modelo
    for r in comum.usos_do_transcript(transcript, desde):
        c = por_modelo[r["modelo"] or modelo_padrao or comum.modelo_config()]
        c.update(r["uso"])
        c["chamadas"] += 1
    return por_modelo


def total_usd(precos, por_modelo):
    """Soma em US$; None se algum modelo não tiver preço por token."""
    soma = 0.0
    for modelo, c in por_modelo.items():
        v = comum.custo_usd(precos, modelo, **{k: c[k] for k in CAMPOS})
        if v is None:
            return None
        soma += v
    return soma


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sessao", help="ID da sessão (padrão: a atual)")
    ap.add_argument("--transcript", help="arquivo de transcript (padrão: o que o hook gravou para a sessão)")
    ap.add_argument("--desde", help='início, hora local: "AAAA-MM-DD HH:MM"')
    ap.add_argument("--ultimos-min", type=int, help="só os últimos N minutos")
    ap.add_argument("--titulo", default="Custo real", help="título do relatório")
    ap.add_argument("--md", help="grava o relatório neste arquivo Markdown")
    a = ap.parse_args()

    sid = a.sessao or comum.sessao_atual()
    sessao = comum.ler_sessao(sid) if sid else {}
    transcript = a.transcript or sessao.get("transcript")
    if not transcript:
        sys.exit("Sem transcript para a sessão: ele é gravado pelo hook agentStop no fim da primeira resposta. Use --transcript <arquivo>.")

    desde = None
    if a.ultimos_min:
        desde = comum.iso_de(time.time() - a.ultimos_min * 60)
    elif a.desde:
        try:
            desde = comum.iso_de(datetime.strptime(a.desde, "%Y-%m-%d %H:%M").astimezone().isoformat())
        except ValueError:
            sys.exit('Use --desde "AAAA-MM-DD HH:MM".')

    precos = comum.carregar_precos()
    por_modelo = somar(transcript, desde)
    periodo = "sessão inteira"
    if desde:
        periodo = "desde " + datetime.strptime(desde, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone().strftime("%d/%m/%Y %H:%M")
    linhas = [
        f"# {a.titulo}",
        "",
        f"- Sessão: `{sid or '—'}`",
        f"- Transcript: `{transcript}`",
        f"- Período: {periodo}",
        f"- Gerado em: {time.strftime('%d/%m/%Y %H:%M')}",
        "",
    ]
    if por_modelo:
        linhas += [
            "| Modelo | Chamadas | Entrada | Escrita cache | Leitura cache | Saída | AI Credits | US$ |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        total = collections.Counter()
        for modelo, c in sorted(por_modelo.items(), key=lambda kv: -kv[1]["chamadas"]):
            v = comum.custo_usd(precos, modelo, **{k: c[k] for k in CAMPOS})
            total.update(c)
            linhas.append(
                f"| `{modelo}` | {c['chamadas']} | {comum.mil(c['entrada'])} | {comum.mil(c['escrita'])} | "
                f"{comum.mil(c['leitura'])} | {comum.mil(c['saida'])} | {comum.cred(comum.creditos(precos, v))} | {comum.usd(v)} |"
            )
        soma = total_usd(precos, por_modelo)
        linhas += [
            f"| **Total** | **{total['chamadas']}** | **{comum.mil(total['entrada'])}** | **{comum.mil(total['escrita'])}** | "
            f"**{comum.mil(total['leitura'])}** | **{comum.mil(total['saida'])}** | "
            f"**{comum.cred(comum.creditos(precos, soma))}** | **{comum.usd(soma)}** |",
        ]
    else:
        linhas.append("O transcript não trouxe contagem de tokens: AI Credits não podem ser medidos por aqui. Veja o painel de uso do GitHub.")
    if not desde:
        prompts = sessao.get("prompts", 0)
        mult = comum.multiplicador(precos, comum.modelo_config())
        linhas += ["", f"Premium requests (plano legado): {prompts} prompt(s) contados pelo hook × multiplicador "
                   f"{comum.num(mult)} de `{comum.modelo_config()}` = **{comum.num(None if mult is None else prompts * mult)}**."]
    linhas += ["", comum.AVISO]
    texto = "\n".join(linhas) + "\n"
    print(texto)
    if a.md:
        Path(a.md).write_text(texto, encoding="utf-8")
        print(f"Gravado em {a.md}")


if __name__ == "__main__":
    main()
