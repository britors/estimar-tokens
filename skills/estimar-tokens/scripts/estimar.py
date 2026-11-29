#!/usr/bin/env python3
"""Estima tokens, AI Credits e premium requests de uma lista de etapas no Copilot, com exportação em Markdown.

Cada etapa é "descrição|chamadas|tokens novos em mil". Exemplo:

    estimar.py --etapa "Ler o código|4|8" --etapa "Corrigir e testar|8|15" --contexto 40 --md estimativa.md

AI Credits: a cada chamada o contexto inteiro é relido (do cache, quando o modelo
tem cache), e os tokens novos entram como escrita no cache ou saída. O contexto
cresce com os tokens novos de cada etapa.

Premium requests (plano legado): só os prompts do usuário contam, cada um vezes o
multiplicador do modelo; as chamadas de ferramenta do agente não contam.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402

FRACAO_SAIDA = 0.3  # parte dos tokens novos que é saída do modelo; o resto vira escrita no cache
CONTEXTO_PADRAO = 30_000  # o VS Code não informa o contexto: sem --contexto, usa este valor


def ler_etapas(itens):
    etapas = []
    for item in itens:
        partes = [p.strip() for p in item.split("|")]
        if len(partes) != 3:
            sys.exit(f'Etapa inválida: "{item}". Use "descrição|chamadas|tokens novos em mil".')
        try:
            etapas.append((partes[0], int(partes[1]), float(partes[2].replace(",", ".")) * 1000))
        except ValueError:
            sys.exit(f'Etapa inválida: "{item}". Chamadas e tokens novos precisam ser números.')
    return etapas


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--etapa", action="append", default=[], help='"descrição|chamadas|novos em mil" (repita)')
    ap.add_argument("--arquivo", help="arquivo com uma etapa por linha, no mesmo formato")
    ap.add_argument("--contexto", type=float, help=f"contexto atual em mil tokens (padrão: {CONTEXTO_PADRAO // 1000})")
    ap.add_argument("--modelo", help="modelo do Copilot (padrão: o de `modo.py config --modelo`)")
    ap.add_argument("--prompts", type=int, default=1, help="prompts do usuário que a tarefa vai levar (premium requests; padrão 1)")
    ap.add_argument("--auto", action="store_true", help="modelo escolhido pelo modo Auto (desconto de 10%%)")
    ap.add_argument("--titulo", default="Estimativa", help="título do relatório")
    ap.add_argument("--md", help="grava a estimativa neste arquivo Markdown")
    ap.add_argument("--registrar", metavar="SESSAO", help="grava o total como estimativa do pedido atual (modo estimativa)")
    a = ap.parse_args()

    itens = list(a.etapa)
    if a.arquivo:
        itens += [l for l in Path(a.arquivo).read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    etapas = ler_etapas(itens)
    if not etapas:
        sys.exit("Nenhuma etapa. Use --etapa ou --arquivo.")

    precos = comum.carregar_precos()
    modelo = a.modelo or comum.modelo_config()
    desconto = 1 - precos.get("desconto_auto", 0.1) if a.auto else 1
    p = comum.preco_modelo(precos, modelo)
    if not p or "entrada" not in p:
        print(f"Aviso: sem preço por token para {modelo}; AI Credits e US$ ficam em branco.", file=sys.stderr)
    contexto = a.contexto * 1000 if a.contexto is not None else CONTEXTO_PADRAO
    origem = "informado" if a.contexto is not None else "padrão; passe --contexto com o tamanho da conversa"

    linhas = [
        f"# {a.titulo}",
        "",
        f"- Data: {time.strftime('%d/%m/%Y %H:%M')}",
        f"- Modelo: `{modelo}`" + (" (Auto, −10%)" if a.auto else ""),
        f"- Contexto inicial: {comum.mil(contexto)} tokens ({origem})",
        "",
        "| # | Etapa | Chamadas | Tokens novos | Tokens processados | AI Credits | US$ |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    tot_ch = tot_novos = tot_proc = 0
    tot_usd = 0.0
    for i, (desc, chamadas, novos) in enumerate(etapas, 1):
        relidos = chamadas * contexto
        saida = novos * FRACAO_SAIDA
        valor = comum.custo_usd(precos, modelo, escrita=novos - saida, leitura=relidos, saida=saida)
        valor = None if valor is None else valor * desconto
        linhas.append(
            f"| {i} | {desc} | {chamadas} | {comum.mil(novos)} | {comum.mil(relidos + novos)} | "
            f"{comum.cred(comum.creditos(precos, valor))} | {comum.usd(valor)} |"
        )
        tot_ch += chamadas
        tot_novos += novos
        tot_proc += relidos + novos
        tot_usd = None if valor is None or tot_usd is None else tot_usd + valor
        contexto += novos
    mult = comum.multiplicador(precos, modelo)
    premium = None if mult is None else a.prompts * mult * desconto
    linhas += [
        f"| | **Total** | **{tot_ch}** | **{comum.mil(tot_novos)}** | **{comum.mil(tot_proc)}** | "
        f"**{comum.cred(comum.creditos(precos, tot_usd))}** | **{comum.usd(tot_usd)}** |",
        "",
        f"Premium requests (plano legado): {a.prompts} prompt(s) × multiplicador {comum.num(mult)} = **{comum.num(premium)}**.",
        "",
        "Tokens processados = chamadas × contexto (relido do cache) + tokens novos. "
        f"Dos tokens novos, {FRACAO_SAIDA:.0%} contam como saída e o resto como escrita no cache.",
        "",
        comum.AVISO,
    ]
    texto = "\n".join(linhas) + "\n"
    print(texto)
    if a.md:
        Path(a.md).write_text(texto, encoding="utf-8")
        print(f"Gravado em {a.md}")
    if a.registrar:
        import modo

        pedido = modo.ler_pedido(a.registrar) or {"inicio": comum.agora_iso()}
        pedido["estimativa"] = {
            "titulo": a.titulo, "modelo": modelo, "chamadas": tot_ch, "tokens": tot_proc,
            "usd": tot_usd, "creditos": comum.creditos(precos, tot_usd), "prompts": a.prompts, "premium": premium,
        }
        modo.gravar_pedido(a.registrar, pedido)
        print("Estimativa registrada para o relatório estimado x realizado (comparar.py).")


if __name__ == "__main__":
    main()
