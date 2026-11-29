#!/usr/bin/env python3
"""Saldo da franquia mensal do Copilot: AI Credits ou premium requests.

O Copilot não expõe o consumo do usuário por API nem em arquivo local. O saldo
parte do que o usuário leu no painel de uso do GitHub e informou aqui:

    saldo.py --usado 420            # grava o consumo atual (créditos ou premium requests)
    saldo.py --franquia 1500        # franquia própria (Business/Enterprise ou outro valor)
    saldo.py                        # mostra o saldo

A franquia renova no dia 1º, 00:00 UTC; um consumo informado no mês anterior vale zero.
Sai com código 2 sem consumo informado e com 1 quando ele tem mais de 24 horas.
"""

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402

VELHO = 24 * 3600


def inicio_do_mes():
    agora = datetime.now(timezone.utc)
    return agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def proxima_renovacao():
    ini = inicio_do_mes()
    return ini.replace(year=ini.year + 1, month=1) if ini.month == 12 else ini.replace(month=ini.month + 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--usado", type=float, help="consumo do mês lido no painel do GitHub")
    ap.add_argument("--franquia", type=float, help="franquia mensal, se não for a do plano")
    a = ap.parse_args()

    cfg = comum.ler_config()
    premium = comum.cobranca() == "premium"
    unidade = "premium requests" if premium else "AI Credits"
    if a.usado is not None or a.franquia is not None:
        cfg = comum.gravar_config(
            usado={"valor": a.usado, "unidade": unidade, "em": time.time()} if a.usado is not None else None,
            franquia=a.franquia,
        )

    precos = comum.carregar_precos()
    plano = cfg.get("plano")
    tabela = precos.get("franquias_premium" if premium else "franquias_creditos", {})
    franquia = cfg.get("franquia") or tabela.get(plano)
    renova = proxima_renovacao().astimezone().strftime("%d/%m %H:%M")

    print(f"Cobrança: {unidade}. Plano: {plano or 'não informado'}. Franquia: {comum.num(franquia)} {unidade}, renova em {renova}.")
    usado = cfg.get("usado") or {}
    if usado.get("valor") is None or usado.get("unidade") != unidade:
        print(f"Sem consumo informado em {unidade}. Leia o painel de uso do GitHub e rode `saldo.py --usado N`.")
        sys.exit(2)
    if usado["em"] < inicio_do_mes().timestamp():
        print("O consumo informado é do mês anterior: a franquia já renovou. Considere o uso do mês perto de zero e informe de novo.")
        sys.exit(1)
    idade = time.time() - usado["em"]
    horas = int(idade // 3600)
    print(f"- Usado: {comum.num(usado['valor'])} {unidade}, informado há {horas} h.")
    if franquia:
        pct = usado["valor"] / franquia * 100
        print(f"- Livre: {comum.num(max(franquia - usado['valor'], 0))} {unidade} ({100 - pct:.0f}% da franquia; {pct:.0f}% usado).")
    else:
        print("- Franquia desconhecida: informe o plano (`modo.py config --plano pro|pro+|max`) ou `saldo.py --franquia N`.")
    sys.exit(1 if idade > VELHO else 0)


if __name__ == "__main__":
    main()
