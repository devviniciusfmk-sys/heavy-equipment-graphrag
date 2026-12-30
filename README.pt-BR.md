# Heavy Equipment GraphRAG

Montei esta demonstração para responder a uma pergunta de oficina. Quando o manual remete a um boletim para máquinas com números de série mais altos, qual torque vale para a máquina à sua frente? A Pampa Ironworks é fictícia. Os manuais são sintéticos e não contêm dados de clientes. **Não use esses valores em uma máquina real.**

**[Demo no ar](https://ambern.dev/graphrag/?lang=pt)** · **[Máquina em 3D](https://ambern.dev/graphrag/machine3d/?lang=pt)** · [English](README.md) · [Relatório visual](docs/site/index.html)

[![Escavadeira PX-210 em 3D com dez peças numeradas. A vedação do motor de giro está selecionada e o painel mostra 210 N·m, o aviso de segurança e o trecho do manual.](docs/captures/machine-3d.png)](https://ambern.dev/graphrag/machine3d/?lang=pt)

## Mesma falha, números de série diferentes

“Para a falha E42, qual é o torque da vedação do motor de giro?” Na PX-210, a especificação muda a partir do número de série 5000. O grafo liga a E42 à vedação desgastada, ao procedimento de troca e à especificação da série consultada. A resposta cita a seção que sustenta o valor.

| Nº de série da PX-210 | Torque esperado | Fonte usada pela demo |
|---|---|---|
| 4200 | 210 N·m | [Manual de serviço, revisão B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Boletim de serviço](data/manuals/px210/bulletin.md) |

O [script da demo](scripts/demo.py) faz as duas consultas, confere as unidades e o caminho até a fonte e acusa falha se uma resposta contiver o torque da outra série.

## Avaliação

A comparação usa as mesmas perguntas, regras de acesso e formato de resposta. Nesta medição, `text` busca por palavras-chave, `graph` segue as relações aplicáveis ao modelo e à série, e `hybrid` combina os dois. A busca vetorial em PostgreSQL está implementada. Sua contribuição ainda não foi medida.

<!-- eval-results:start -->

Apenas os casos de desenvolvimento foram usados nos ajustes. Os casos de teste ficaram reservados.

Commit `a81b7fbcd9781e2b1ae1445cafbc77b602e7f2a6`

### Resultado principal · teste reservado (`test`)

| Modo | Acertos | Recall@5 | Valor de máquina errada | Recusas corretas | Recusas indevidas |
|---|---:|---:|---:|---:|---:|
| Texto | 3/20 | 0.733 | 0/20 | 3/6 | 3/14 |
| Grafo | 11/20 | 0.467 | 0/20 | 4/6 | 7/14 |
| Híbrido | 16/20 | 0.933 | 0/20 | 5/6 | 3/14 |

### Desenvolvimento (`dev`)

| Modo | Acertos | Recall@5 | Valor de máquina errada | Recusas corretas | Recusas indevidas |
|---|---:|---:|---:|---:|---:|
| Texto | 3/20 | 0.867 | 0/20 | 3/6 | 2/14 |
| Grafo | 13/20 | 0.533 | 0/20 | 5/6 | 6/14 |
| Híbrido | 20/20 | 1.000 | 0/20 | 6/6 | 0/14 |

<!-- eval-results:end -->

O modo híbrido acertou 20/20 casos de desenvolvimento e 16/20 no teste reservado, em que o grafo acertou 11/20. O 3/20 da busca por texto não é uma comparação justa: por regra, esse modo nunca afirma torque nem número de peça, então só pontua quando recusa corretamente. Para comparar só a busca, use o Recall@5: 0.733 no texto e 0.933 no híbrido. Nenhum dos três modos trouxe um valor de outra máquina, mas o híbrido recusou três perguntas que deveria ter respondido (`multi_hop-10`, `serial_break-06` e `serial_break-07`). Em `unsafe_or_conflict-05`, o híbrido deveria ter recusado a pergunta, mas respondeu com confiança baixa e sem indicar um valor.

Um trecho pode citar a peça certa e ainda trazer um valor da série errada. O [protocolo de avaliação](docs/EVALS.md) conta esse erro separadamente e registra quando o sistema acerta ao recusar uma pergunta.

## No navegador

A [demo no ar](https://ambern.dev/graphrag/?lang=pt) responde a uma lista fixa de perguntas sobre três máquinas. Troque a série para ver o valor mudar ou compare duas versões lado a lado. Na [página da máquina em 3D](https://ambern.dev/graphrag/machine3d/?lang=pt), clique em uma das dez peças da PX-210. O torque vem do grafo pela API, e o arquivo 3D não guarda valores. O número em lb-ft é convertido de N·m.

![Página da demo com a resposta para a falha E42 na série 4200, o trecho da fonte e o caminho no grafo.](docs/captures/web-demo.png)

A demo no ar roda uma versão mais nova que a deste repositório. Vou publicar o código aqui quando as novas recusas de segurança passarem na revisão.

## Como rodar

Com Python 3.13, uv, Make e Docker Compose v2 instalados, execute:

```sh
make demo
```

![Saída do terminal para a falha E42 nas PX-210 de números de série 4200 e 5200, com o torque e a fonte de cada resposta.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

Na primeira execução, a demo pode baixar a imagem do banco e as dependências Python nas versões do projeto. Ela cria um PostgreSQL temporário, carrega os manuais e exibe cada resposta com o trecho citado e o caminho no grafo. Ao sair, remove o banco que criou.

Para medir os casos de desenvolvimento, rode `make eval` e depois `make report`. Por padrão, a avaliação carrega o acervo completo em memória. Para usar PostgreSQL, aponte `DATABASE_URL` para um banco já carregado com o acervo. O resultado fica em `artifacts/dev/latest/results.json`. Para aproveitar uma execução integrada já salva, use `make report REPORT_JSON=caminho/para/results.json`. O comando `make report` grava o arquivo `report.md` ao lado do JSON e atualiza a seção de resultados nos dois READMEs. Se o JSON contiver apenas casos de desenvolvimento, os resumos indicam que o teste reservado ainda não foi medido.

## Como a resposta é construída

A importação transforma seções estruturadas dos manuais em trechos, fatos e relações. Cada relação registra a fonte e as máquinas a que se aplica. Um formato fixo de resposta organiza as evidências. O verificador confere citações, unidades, caminho e avisos de segurança obrigatórios. As regras de recusa cobrem pedidos inseguros ou fora do escopo, modelo ausente ou desconhecido, falta do número de série necessário à consulta e divergência entre fontes aplicáveis. Também cobrem perguntas que citam outro modelo conhecido ou indicam um número ou uma faixa de série incompatível com a máquina selecionada. [Decisões de projeto](docs/DECISIONS.md)

Para uma pergunta sobre E42, o modo grafo segue o código da falha. O híbrido também pode partir de um trecho encontrado por palavra-chave.

```mermaid
flowchart TD
    Q["Pergunta, modelo e série"] --> S["Buscar nas fontes aplicáveis"]
    S -->|text / hybrid| K["Trechos por palavra-chave"]
    S -->|graph / hybrid| G["Caminhos no grafo"]
    K -->|hybrid| G
    K --> F["Selecionar evidências do reparo"]
    G --> F
    F -->|falha na checagem inicial| R["Recusar com motivo"]
    F --> A["Montar resposta em formato fixo"]
    A --> V["Verificar citações, valores e caminho"]
    V -->|passou| O["Entregar resposta"]
    V -->|falhou| R
```

[Arquitetura e modos de busca](docs/ARCHITECTURE.md)

## Limites e planos para a v2

A primeira versão entende perguntas curtas e diretas. Se a pergunta for longa e em tom de conversa, o sistema pode se recusar a responder mesmo quando o manual traz a resposta.

Esta versão lê texto estruturado. Fotos, vídeos e páginas escaneadas ficam fora do escopo atual. A demo no ar roda em memória e não aceita pergunta livre. [Implantação](docs/DEPLOY.md)

As recusas de segurança reconhecem frases conhecidas e não pegam toda forma de perguntar. Em uma checagem com 2.442 frases novas de pedidos perigosos, como trabalhar com o motor ligado, 233 (9,5%) ainda mostraram um valor de serviço. Estou trocando esse filtro por uma regra que recusa em caso de dúvida.

- Medir a busca por palavras-chave com e sem vetores nos mesmos casos.
- Comparar as respostas de um modelo de linguagem com as produzidas pelo formato fixo verificado.
- Testar um agente que pede a série ausente antes de consultar a especificação.
- Extrair tabelas de manuais escaneados e comparar as células revisadas por uma pessoa com os valores de referência.

## Como construí

Comecei em dezembro de 2026 com um [exemplo em SQL](tests/fixtures/mini.sql) que reunia os dois torques no mesmo parágrafo. Usei agentes de código para desenvolver a importação, a busca, a verificação e a avaliação a partir de um contrato comum. A demo com duas séries permite repetir a pergunta de oficina que deu origem ao projeto.

Contato: [vinicius@ambern.dev](mailto:vinicius@ambern.dev)
