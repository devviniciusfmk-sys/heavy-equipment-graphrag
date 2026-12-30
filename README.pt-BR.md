# Heavy Equipment GraphRAG

**O torque certo para este número de série, com a fonte que comprova.**

[![ci](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml/badge.svg)](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml) Python 3.13 · FastAPI · PostgreSQL + pgvector · [MIT](LICENSE)

**[Demo no ar](https://ambern.dev/graphrag/?lang=pt)** · **[Máquina em 3D](https://ambern.dev/graphrag/machine3d/?lang=pt)** · [Arquitetura](docs/ARCHITECTURE.md) · [Avaliação](docs/EVALS.md) · [English](README.md)

[![Escavadeira PX-210 em 3D com dez peças numeradas. A vedação do motor de giro está selecionada e o painel mostra 210 N·m, o aviso de segurança e o trecho do manual.](docs/captures/machine-3d.png)](https://ambern.dev/graphrag/machine3d/?lang=pt)

Manual de serviço muda conforme o número de série. Um boletim troca o valor do torque, e a página antiga continua na pasta. A busca por palavra acha as duas e não sabe qual vale. Fiz este projeto para responder pela máquina que está na sua frente e citar a página.

> O fabricante, as máquinas e os manuais são fictícios. **Não use esses valores em uma máquina real.**

## O que ele faz

- **Responde pelo número de série.** Cada ligação do grafo guarda o modelo e a faixa de série a que se aplica.
- **Cita a fonte.** Cada valor vem com a seção do manual e o caminho da falha até a causa, o procedimento e a especificação.
- **Confere antes de responder.** Um verificador compara citação, unidade, caminho e aviso de segurança com a fonte. Se algo falha, a resposta é recusada.
- **Recusa com motivo.** Modelo desconhecido, série ausente, manuais em conflito e pedidos que ele reconhece como perigosos são recusados. Os [limites](#limites-conhecidos) mostram o que ainda escapa.

Não há modelo de linguagem na resposta. Um formato fixo escreve o texto, e todo valor pode ser rastreado.

## Uma falha, duas respostas

“Para a falha E42, qual é o torque da vedação do motor de giro?”

| Série da PX-210 | Torque | Fonte |
|---|---|---|
| 4200 | 210 N·m | [Manual de serviço, revisão B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Boletim de serviço](data/manuals/px210/bulletin.md) |

![Página da demo com a resposta para a falha E42 na série 4200, o trecho da fonte e o caminho no grafo.](docs/captures/web-demo.png)

## Como funciona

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

[Arquitetura](docs/ARCHITECTURE.md) · [Decisões de projeto](docs/DECISIONS.md)

## Resultados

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

Compare os modos pelo Recall@5: 0.733 no texto e 0.933 no híbrido. O modo texto nunca informa um valor, por regra, então o 3/20 dele não é uma base justa. O [protocolo de avaliação](docs/EVALS.md) lista cada erro do híbrido.

## Limites conhecidos

| Área | Hoje | Próximo passo |
|---|---|---|
| Pedidos perigosos | As recusas reconhecem frases conhecidas. Em uma [checagem com 2.442 frases novas](docs/EVALS.md#safety-phrasing-check), 233 (9,5%) ainda mostraram um valor de serviço. | Uma regra que recusa em caso de dúvida está em revisão. |
| Jeito de perguntar | Perguntas curtas e diretas funcionam melhor. As longas podem ser recusadas. | Pedir a série que falta em vez de recusar. |
| Busca vetorial | Implementada no PostgreSQL. A contribuição não foi medida. | Mesmos casos, com e sem vetores. |
| Entrada | Só texto estruturado. Sem fotos, vídeos ou páginas escaneadas. | Tabelas de manuais escaneados. |
| Demo no ar | Só perguntas prontas. Roda uma versão mais nova que a deste repositório. | Publicar o código com a nova regra de segurança. |

## Como rodar

Você precisa de Python 3.13, [uv](https://docs.astral.sh/uv/), Make e Docker Compose v2.

```sh
make demo   # PostgreSQL temporário, carrega os manuais e faz as duas perguntas
make test   # testes
make eval   # 20 casos de desenvolvimento, sem banco
```

![Saída do terminal para a falha E42 nas PX-210 de números de série 4200 e 5200, com o torque e a fonte de cada resposta.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

## Repositório

| Pasta | Conteúdo |
|---|---|
| `src/equip` | Importação, busca, resposta, verificador, API e linha de comando |
| `migrations` | Esquema PostgreSQL de seções, vetores e ligações do grafo |
| `data` | Manuais, boletins, peças e relatos de campo sintéticos |
| `evals` | Casos, corretores e resultados salvos |
| `docs` | [Arquitetura](docs/ARCHITECTURE.md), [decisões](docs/DECISIONS.md), [avaliação](docs/EVALS.md), [implantação](docs/DEPLOY.md) |

## Como construí

Comecei em dezembro de 2026 com um [exemplo em SQL](tests/fixtures/mini.sql) que reunia os dois torques no mesmo parágrafo. Usei agentes de código para desenvolver a importação, a busca, a verificação e a avaliação a partir de um contrato comum.

**Vinicius Fernandes** · [vinicius@ambern.dev](mailto:vinicius@ambern.dev) · [ambern.dev](https://ambern.dev)
