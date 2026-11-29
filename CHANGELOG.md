# Changelog

## 2.0.0-copilot — 29/11/2026 (branch `copilot-vscode`)

Porte para o GitHub Copilot no VS Code (agent mode).

- Empacotado como plugin de agente do VS Code no formato Copilot (`plugin.json` e `hooks.json` na raiz, `${PLUGIN_ROOT}`), com hooks `sessionStart`, `userPromptSubmitted` e `agentStop`.
- Custo nas duas cobranças do Copilot: AI Credits (tokens × preço do modelo) e premium requests do plano legado (prompts × multiplicador). A escolha é feita em `modo.py config --cobranca creditos|premium`.
- `references/precos.json` com os preços, multiplicadores e franquias do Copilot, consultados em 29/11/2026.
- `scripts/saldo.py` calcula o saldo pela franquia do plano e pelo consumo informado (`--usado`, `--franquia`), com renovação no dia 1º. O Copilot não expõe o consumo por API.
- `scripts/custo_real.py` e `scripts/comparar.py` leem o uso de tokens do transcript informado pelo `agentStop`, em formato tolerante. Sem contagem, mostram só os premium requests.
- As instruções do modo estimativa entram no `sessionStart`, porque o Copilot descarta a saída de `userPromptSubmitted`.
- Skill de configuração renomeada para `/estimar-tokens-setup`: pergunta o início ligado, a cobrança, o plano e o modelo.
- Removidos `statusline.py` e `calibrar.py`, que dependiam da status line e dos registros do Claude Code. Os dados do usuário ficam em `~/.copilot/estimar-tokens/`.

## 1.4.0 — 11/11/2026

- Modo estimativa por sessão, ligado com `/estimar-tokens on` e desligado com `/estimar-tokens off` (`scripts/modo.py`). Ligado, todo pedido tem estimativa antes e relatório estimado x realizado no fim; o hook Stop cobra o relatório uma vez se ele faltar.
- `/estimar-tokens:setup`: pergunta se as sessões novas começam com o modo estimativa ligado (`modo.py config on|off`, hook SessionStart).
- `scripts/estimar.py --registrar <sessão>`: grava a estimativa do pedido.
- `scripts/comparar.py`: tabela estimado x realizado (chamadas, tokens, US$) desde o início do pedido, com subagentes, exportável em Markdown.
- O hook de lembrete (`hooks/lembrete.py`) foi substituído pelo modo estimativa; quem tinha o arquivo antigo `~/.claude/estimar-tokens/lembrete` começa as sessões novas com o modo ligado, até rodar o setup.

## 1.3.0 — 10/11/2026

- Status line: os percentuais de 5 h, 7 dias e contexto aparecem como barras (`5h ███▍░░░░ 42%`).
- Status line: segunda linha com os tokens e o custo em US$ da sessão, com os subagentes. A leitura do registro é incremental, com cache em `~/.claude/estimar-tokens/sessoes/`.

## 1.2.0 — 10/11/2026

- Custo em US$: `references/precos.json` traz os preços por modelo, com os multiplicadores de cache; dá para sobrescrever em `~/.claude/estimar-tokens/precos.json`.
- `scripts/estimar.py`: estimativa por etapa em tokens e US$, exportável em Markdown (`--md`).
- `scripts/custo_real.py`: custo real de uma sessão, com subagentes, por modelo e período, exportável em Markdown (`--md`).
- SKILL.md: aviso de custo em US$, custo de cache frio depois de pausas e seção de exportação.

## 1.1.0 — 09/11/2026

- Saldo real: `scripts/statusline.py` mostra e grava o uso dos limites de 5 h e 7 dias e do contexto; `scripts/saldo.py` lê o último retrato.
- `scripts/calibrar.py` mede o custo real de cada ferramenta no histórico local (`--dias`, `--projeto`, `--salvar`).
- SKILL.md:
  - novo modelo de estimativa: chamadas × contexto + acréscimos;
  - decisões tomadas a partir do saldo;
  - descrição bilíngue, em terceira pessoa.
- `references/custos.md`: tabela padrão com valores medidos.
- Hook opcional `UserPromptSubmit`, desligado por padrão.
- README em português e inglês; CI que valida o plugin.

## 1.0.0 — 09/11/2026

- Primeira versão: a skill, o ícone e o marketplace.
