---
name: estimar-tokens-setup
description: Configura o estimar-tokens no Copilot do VS Code, com o modo estimativa nas sessões novas, a cobrança (AI Credits ou premium requests), o plano e o modelo. Use quando o usuário digitar /estimar-tokens-setup. Configures estimate mode, billing unit, plan and model.
argument-hint: "[on|off]"
disable-model-invocation: true
---

# Configurar o estimar-tokens

O script fica em `../estimar-tokens/scripts/modo.py`, a partir da pasta deste SKILL.md. Use o caminho absoluto e `python3`, ou `python` no Windows.

1. Rode `python3 <script> config` e mostre a configuração atual.
2. Pergunte o que faltar. Se o usuário já passou `on` ou `off`, use essa resposta para o primeiro item.
   - **Iniciar ligado?** Com `on`, toda sessão nova começa com o modo estimativa: estimativa antes de cada pedido e relatório estimado x realizado no fim. Com `off`, o usuário liga quando quiser, com `/estimar-tokens on`.
   - **Cobrança:** `creditos` para AI Credits, a cobrança por uso em vigor desde 1º/6/2026. `premium` para premium requests, só no plano anual legado Pro/Pro+.
   - **Plano:** `pro`, `pro+` ou `max`. Em Business/Enterprise, peça a franquia por usuário e grave com `../estimar-tokens/scripts/saldo.py --franquia N`.
   - **Modelo** que o usuário mais usa no Copilot, por exemplo `claude-sonnet-4.6` ou `gpt-5.3-codex`. Ele é o padrão das estimativas.
3. Grave tudo de uma vez: `python3 <script> config on|off --cobranca creditos|premium --plano <plano> --modelo <modelo>`. Depois confirme o que ficou.
4. Sugira informar o consumo do mês, lido no painel de uso do GitHub: `python3 ../estimar-tokens/scripts/saldo.py --usado N`.

O início ligado vale para as sessões que começarem depois. Na sessão atual, o usuário usa `/estimar-tokens on` ou `/estimar-tokens off`.
