---
name: estimar-tokens
description: Esta skill deve ser usada antes de tarefas com vários passos, builds, CI, revisões ou leitura de muitos arquivos, e quando o usuário pedir para "estimar tokens", "quanto vai gastar", "quantos créditos", "quantos premium requests", "temos saldo?" ou "não estoure a franquia". This skill should be used before multi-step tasks, builds, CI or large reads, and when the user asks to "estimate tokens", "how many credits", "how many premium requests", "how much quota is left" or "don't run out of allowance".
argument-hint: "[on|off]"
---

# Estimar o custo antes de agir (Copilot no VS Code)

Objetivo: a franquia do mês não pode acabar no meio de uma tarefa. Antes de cada etapa, estime o custo, compare com o saldo e só comece o que cabe.

Os scripts citados ficam na pasta `scripts/`, ao lado deste SKILL.md. Use o caminho absoluto deles e rode com `python3`, ou `python` no Windows.

O Copilot cobra de dois jeitos. `modo.py config` diz qual vale para este usuário:

- **AI Credits** (padrão, cobrança por uso desde 1º/6/2026): tokens de entrada, cache e saída vezes o preço do modelo. 1 crédito = US$ 0,01. Cada chamada do agente relê o contexto, então o custo cresce com as chamadas.
- **Premium requests** (plano anual legado Pro/Pro+): só os prompts do usuário contam, cada um vezes o multiplicador do modelo. Chamadas de ferramenta não contam. O que pesa é o modelo e o número de idas e voltas com o usuário.

## Modo estimativa: `/estimar-tokens on` e `/estimar-tokens off`

Se a skill foi chamada com `on` ou `off`, o usuário está ligando ou desligando o **modo estimativa**. O hook já aplicou a troca: rode `python3 <pasta desta skill>/scripts/modo.py status` e diga em que estado ficou. Se não tiver pegado, rode `modo.py on` ou `modo.py off`. Não estime esse pedido.

O modo vale para a sessão atual. Para as sessões novas já começarem ligadas, indique `/estimar-tokens-setup`. Com o modo ligado, o hook do início da sessão informa o ID dela, e **todo** pedido segue esta skill, mesmo os pequenos:

1. **Antes de agir:** estime e registre:
   `python3 <pasta desta skill>/scripts/estimar.py --registrar <sessão> --titulo "<pedido>" --contexto <mil tokens> --etapa "..."`.
   Avise o custo numa linha e siga a tabela da seção 4.
2. **Ao terminar:** rode `python3 <pasta desta skill>/scripts/comparar.py --sessao <sessão>` e mostre a tabela estimado x realizado. Se o realizado passou de 1,5× o estimado, diga numa linha o que custou mais que o previsto.

No Copilot, o hook não consegue lembrar você a cada pedido. Se você esquecer o relatório, o hook de fim pede uma vez. No plano legado, essa volta extra pode contar como mais um premium request, então não esqueça.

## 1. Ler o saldo

Rode `python3 <pasta desta skill>/scripts/saldo.py`. O Copilot não expõe o consumo por API: o saldo parte do que o usuário leu no painel de uso do GitHub.

- **Código 0:** consumo informado nas últimas 24 horas. Use os números.
- **Código 1:** informado há mais tempo, ou num mês anterior. Use com cautela e peça um número novo antes de uma tarefa grande.
- **Código 2:** nenhum consumo informado. Diga ao usuário uma vez que ele pode informar com `saldo.py --usado N` e siga só com estimativas.

A franquia renova no dia 1º às 00:00 UTC.

## 2. Tabela de custos

Use `references/custos.md` para saber quanto cada chamada acrescenta ao contexto. Os preços por modelo ficam em `references/precos.json`. Se o modelo da sessão não estiver lá, avise e peça para o usuário completar a tabela em `~/.copilot/estimar-tokens/precos.json`.

## 3. Estimar cada etapa

Quebre a tarefa em etapas que terminem num **estado consistente**: commit feito, PR aberto, pacote enviado, relatório salvo. Nunca deixe estado público pela metade.

```
tokens ≈ chamadas × contexto atual  +  soma do que cada chamada acrescenta
```

- **Contexto atual:** o VS Code não informa. Estime pelo tamanho da conversa: instruções, arquivos anexados e mensagens. Passe em `--contexto`, em mil tokens.
- **O que cada chamada acrescenta:** vem da tabela de custos.
- **Premium requests:** passe em `--prompts` quantos prompts do usuário a tarefa vai levar. O padrão é 1. Some uma volta para cada pergunta que você precisar fazer.
- **Modo Auto:** se o usuário usa a escolha automática de modelo, passe `--auto`, que dá 10% de desconto.

```
python3 <pasta desta skill>/scripts/estimar.py --etapa "descrição|chamadas|novos em mil" [--etapa ...] --contexto 40 [--modelo <id>]
```

## 4. Avisar e decidir

Antes de executar, diga numa linha: `Próxima etapa: <o quê>. Estimativa: ~N créditos (~US$ X)` ou, no plano legado, `~N premium requests`.

| Situação | O que fazer |
| --- | --- |
| Etapa até 1% da franquia e saldo acima de 20% | Avise e siga. |
| Etapa de 1% a 5% da franquia | Avise e siga, a não ser que o usuário tenha pedido para confirmar. |
| Etapa acima de 5% da franquia, ou modelo com multiplicador alto (10× ou mais) | **Pergunte antes** e proponha uma versão mais barata: menos chamadas, outro modelo, menos idas e voltas. |
| Saldo abaixo de 20% | Só etapas pequenas. Lembre a data de renovação. |
| Saldo abaixo de 10%, ou a etapa não cabe no que resta | Não comece. Termine num estado consistente, resuma o que falta e proponha continuar depois da renovação ou com orçamento extra. |

Sem saldo informado, use os valores absolutos: até 20 créditos (ou 1 premium request), siga; acima de 100 créditos (ou 10 premium requests), pergunte antes.

Durante a execução, se a etapa passar de 1,5× o estimado, pare num ponto consistente e avise.

## 5. Gastar menos

- Filtre a saída dos comandos no terminal: `grep`, `head`, `tail`, `wc -l`. Nunca jogue um log ou diff inteiro no contexto.
- Leia só o trecho necessário dos arquivos.
- Junte comandos independentes numa chamada só. Em AI Credits, cada chamada relê o contexto inteiro.
- No plano legado, junte as perguntas ao usuário numa só: cada resposta dele é um novo premium request.
- Não repita pesquisa já feita na conversa.
- Em conversa muito longa, prefira terminar a etapa e sugerir uma conversa nova.

## 6. Exportar em Markdown

Quando o usuário pedir a estimativa ou o custo num arquivo, ou ao fechar uma tarefa grande:

- **Estimativa:** `scripts/estimar.py ... --titulo "<tarefa>" --md <arquivo>.md`.
- **Custo real:** `scripts/custo_real.py --md <arquivo>.md`, com `--ultimos-min N` ou `--desde "AAAA-MM-DD HH:MM"` para só o período da tarefa.

O custo real em tokens vem do transcript da sessão, que o hook de fim informa. O formato dele não é API estável do Copilot: se o relatório disser que não há contagem de tokens, diga ao usuário que o valor real está no painel de uso do GitHub. Ao mostrar valores, diga que são estimativas pela tabela de preços, não a fatura.

## Recursos

- `scripts/modo.py`: liga, desliga e mostra o modo estimativa (`on`, `off`, `status`), configura cobrança, plano, modelo e sessões novas (`config`) e é o hook.
- `scripts/estimar.py`: etapas → tokens, AI Credits, US$ e premium requests (`--md` exporta, `--registrar` grava para o relatório).
- `scripts/comparar.py`: estimado x realizado do pedido atual (`--md` exporta).
- `scripts/custo_real.py`: custo real da sessão pelo transcript (`--md` exporta).
- `scripts/saldo.py`: franquia, consumo informado e saldo (`--usado N`, `--franquia N`).
- `references/precos.json`: preços por token, multiplicadores e franquias; complete em `~/.copilot/estimar-tokens/precos.json`.
- `references/custos.md`: quanto cada tipo de chamada acrescenta ao contexto.
