<p align="center">
  <img src="assets/icon.svg" alt="Ícone do estimar-tokens: um medidor com a agulha antes da zona vermelha" width="128">
</p>

# estimar-tokens para o Copilot do VS Code

[Português](#português) · [English](#english)

> Este é o branch `copilot-vscode`, um porte do plugin para o **GitHub Copilot no VS Code (agent mode)**. A versão para o Claude Code fica no branch [`main`](https://github.com/britors/estimar-tokens).

## Português

Plugin de agente do VS Code que estima quanto cada etapa de uma tarefa vai custar no Copilot, **antes** de executar, e compara com o saldo da sua franquia do mês. Assim a franquia não acaba no meio de uma tarefa.

### As duas cobranças do Copilot

| | AI Credits (padrão) | Premium requests (legado) |
| --- | --- | --- |
| Quem usa | Cobrança por uso, em vigor desde 1º/6/2026 | Planos anuais Pro/Pro+ que ficaram no modelo antigo |
| O que conta | Tokens de entrada, cache e saída × preço do modelo; 1 crédito = US$ 0,01 | Cada prompt do usuário × multiplicador do modelo; chamadas de ferramenta não contam |
| Franquia | Pro 1.500, Pro+ 7.000, Max 20.000 créditos/mês | Pro 300, Pro+ 1.500 requests/mês |

O plugin calcula as duas. Você escolhe qual é a sua em `/estimar-tokens-setup`.

### O que ele faz

- **Estima cada etapa** em tokens, AI Credits, US$ e premium requests, pelo modelo `chamadas × contexto + acréscimos`, com os preços do Copilot por modelo.
- **Modo estimativa** (`/estimar-tokens on|off`): com ele ligado, todo pedido tem estimativa antes e relatório **estimado x realizado** no fim.
- **Mostra o saldo da franquia** a partir do consumo que você lê no painel do GitHub e informa ao plugin. A franquia renova no dia 1º.
- **Mostra o custo real** da sessão, lido do transcript do Copilot, quando ele traz a contagem de tokens.
- **Exporta em Markdown** a estimativa, o comparativo e o custo real.
- **Quebra a tarefa em etapas seguras** e orienta o agente a gastar menos.

### Instalação

Requer o VS Code com plugins de agente habilitados (`chat.plugins.enabled`) e Python 3 no PATH (`python3`, ou `python` no Windows).

1. Na paleta de comandos, rode **Chat: Install Plugin from Source**.
2. Informe a URL do repositório com este branch: `https://github.com/britors/estimar-tokens` (branch `copilot-vscode`).

Também dá pelo editor **Agent Customizations** › **Plugins** › **+**, com a URL do Git ou uma pasta local clonada:

```bash
git clone -b copilot-vscode https://github.com/britors/estimar-tokens.git ~/src/estimar-tokens-copilot
```

### Configurar

No chat do Copilot, rode `/estimar-tokens-setup`. Ele pergunta:

- se as sessões novas começam com o modo estimativa ligado;
- qual é a sua cobrança (AI Credits ou premium requests);
- o seu plano e o modelo que você mais usa.

Equivale a:

```bash
python3 skills/estimar-tokens/scripts/modo.py config on --cobranca creditos --plano pro --modelo claude-sonnet-4.6
```

Depois, informe o consumo do mês que aparece no painel de uso do GitHub (ícone do Copilot na barra de status do VS Code, ou `github.com/settings/billing`):

```bash
python3 skills/estimar-tokens/scripts/saldo.py --usado 420
```

Em Business/Enterprise, informe também a franquia por usuário: `saldo.py --franquia N`.

### Uso

- `/estimar-tokens on` ou `/estimar-tokens off`: liga ou desliga o modo estimativa na sessão.
- Peça "quanto vai custar?", "temos saldo?" ou "estime antes de fazer", e a skill entra.
- Direto no terminal:

```bash
S=skills/estimar-tokens/scripts
python3 $S/estimar.py --etapa "Ler o código|4|8" --etapa "Corrigir e testar|8|15" --contexto 40 --md estimativa.md
python3 $S/saldo.py
python3 $S/custo_real.py --ultimos-min 30 --md custo.md
```

### Limites do porte

O Copilot do VS Code expõe bem menos que o Claude Code, e o porte tem estes limites:

- **Sem saldo automático.** Não há API nem arquivo local com o consumo do usuário. O saldo parte do número que você informa, e o plugin avisa quando ele está velho.
- **Sem status line.** O VS Code não tem barra configurável para isso. O contexto atual também não é informado: o agente estima o tamanho da conversa e passa em `--contexto`.
- **Lembrete só no início da sessão.** A saída do hook `userPromptSubmitted` é descartada pelo Copilot. As instruções entram uma vez, no `sessionStart`, e o hook `agentStop` cobra o relatório se ele faltou. No plano legado, essa volta extra pode contar como mais um premium request.
- **Custo real depende do transcript.** O formato do transcript não é API estável do Copilot. O plugin procura contagens de tokens nos nomes usuais. Se não achar, diz isso e mostra só os premium requests, contados pelos prompts.
- **Sem calibração** pelo histórico: a tabela `references/custos.md` vem de medições no Claude Code e serve como ordem de grandeza.
- **Preços mudam.** `references/precos.json` foi consultado em 29/11/2026. Complete ou corrija em `~/.copilot/estimar-tokens/precos.json`, com o mesmo formato.

### Estrutura

```
plugin.json                      manifesto do plugin (formato Copilot)
hooks.json                       hooks sessionStart, userPromptSubmitted e agentStop
skills/estimar-tokens/           skill principal
  SKILL.md
  references/precos.json         preços por token, multiplicadores e franquias
  references/custos.md           quanto cada chamada acrescenta ao contexto
  scripts/modo.py                modo estimativa, configuração e hooks
  scripts/estimar.py             etapas → tokens, créditos, US$ e premium requests
  scripts/comparar.py            estimado x realizado do pedido
  scripts/custo_real.py          custo real pelo transcript
  scripts/saldo.py               franquia e saldo
skills/estimar-tokens-setup/     /estimar-tokens-setup
```

Os dados do usuário ficam em `~/.copilot/estimar-tokens/` (ou `$COPILOT_HOME/estimar-tokens/`).

## English

A VS Code agent plugin for **GitHub Copilot (agent mode)**. It estimates what each step of a task will cost before running it and compares that with your monthly allowance. It handles both Copilot billing models: **AI Credits** (usage-based, tokens × model price, the default since June 1, 2026) and legacy **premium requests** (user prompts × model multiplier).

- Install: run **Chat: Install Plugin from Source** and give it this repository on branch `copilot-vscode`. It needs Python 3 on PATH.
- Configure: run `/estimar-tokens-setup`, then record this month's usage from the GitHub usage dashboard with `saldo.py --usado N`.
- Use: `/estimar-tokens on|off` toggles estimate mode. When it is on, every request gets an estimate first and an estimated-vs-actual report at the end.
- Limits: Copilot exposes no usage API and no status line, and its hooks can't inject a reminder on each prompt. The actual cost depends on the transcript format, which is not a stable API. See "Limites do porte" above.

## Licença / License

GPL-3.0-only. Veja [LICENSE](LICENSE).
