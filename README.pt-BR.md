# Heavy Equipment GraphRAG

**O torque certo para este número de série, com a fonte que comprova.**

[![ci](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml/badge.svg)](https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag/actions/workflows/ci.yml) Python 3.13 · FastAPI · PostgreSQL + pgvector · [MIT](LICENSE)

**[Demo no ar](https://ambern.dev/graphrag/)** · **[Máquina em 3D](https://ambern.dev/graphrag/machine3d/)** · [Arquitetura](docs/ARCHITECTURE.md) · [Avaliação](docs/EVALS.md) · [English](README.md)

Feito por Vinicius Fernandes. Seu manual muda por modelo e série? vinicius@ambern.dev

[![A apresentação 3D da página inicial, em sete etapas. Um código de falha leva à seção do manual para a série 4200 e ao seu torque. A mesma pergunta para a série 5200 chega a um boletim de serviço que troca o valor por 245 N·m. Um pedido para pular uma etapa de segurança é recusado, e um reparo revisado vira um cartão para treinar a equipe.](docs/captures/home-3d-en.gif)](https://ambern.dev/graphrag/)

*A apresentação 3D da página inicial, gravada de uma cópia local do site. A máquina, os manuais e os valores são fictícios.*

Manual de serviço muda conforme o número de série. Um boletim troca o valor do torque, e a página antiga continua na pasta. A busca por palavra acha as duas e não sabe qual vale. Fiz este projeto para responder pela máquina que está na sua frente e citar a fonte.

> O fabricante, as máquinas e os manuais são fictícios. **Não use esses valores em uma máquina real.**

## O que ele faz

- **Responde pelo número de série.** Cada ligação do grafo guarda o modelo e a faixa de série a que se aplica.
- **Cita a fonte.** Cada valor vem com a seção do manual e o caminho da falha até a causa, o procedimento e a especificação.
- **Confere antes de responder.** Um verificador compara citação, unidade, caminho e aviso de segurança com a fonte. Se algo falha, a resposta é recusada.
- **Na dúvida, pergunta antes.** Se a pergunta tem uma palavra que ele não conhece, nenhum valor aparece até você confirmar que a máquina está bloqueada.
- **Recusa com motivo.** Modelo desconhecido, série ausente, manuais em conflito e pedidos que ele reconhece como perigosos são recusados.

Não há modelo de linguagem na resposta. Um formato fixo escreve o texto, e todo valor pode ser rastreado.

## Uma falha, duas respostas

“For fault E42, what torque applies to the swing motor seal?”

Em português: para a falha E42, qual é o torque da vedação do motor de giro? O sistema entende perguntas em inglês.

| Série da PX-210 | Torque | Fonte |
|---|---|---|
| 4200 | 210 N·m | [Manual de serviço, revisão B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Boletim de serviço](data/manuals/px210/bulletin.md) |

A apresentação da página inicial mostra esse par nas cenas 4 e 5.

## As páginas

- **Início.** O filme com capítulos, uma apresentação 3D com uma falha, dois números de série e dois valores de torque, e depois a PX-210 fictícia com as perguntas prontas. Abaixo: o que a equipe fornece, como medir o resultado e o que o código faz com dados e acesso.
- **Fontes reais.** Uma pergunta livre, respondida só com as fichas revisadas do M9, a norma 30 CFR 56.14105 e sete casos da MSHA. Toda resposta leva ao original, e há limite por dia.
- **Máquina em 3D, Avaliação e Como funciona.** A máquina com as dez peças, as notas da seção seguinte e o caminho da resposta.

| | Computador | Celular |
|---|---|---|
| **Início** | ![Página inicial no computador, em inglês. O título diz que o torque certo para a série vem com a fonte que o comprova. Abaixo, o filme mostra uma página do manual com 210 N·m, ao lado da lista de capítulos.](docs/captures/home-desktop-en.png) | ![Página inicial no celular, com o mesmo título, dois botões e o filme.](docs/captures/home-mobile-en.png) |
| **Fontes reais** | ![Página Fontes reais no computador. Mostra a caixa de pergunta, as três fontes de onde a página responde e perguntas sugeridas.](docs/captures/real-sources-desktop-en.png) | ![Página Fontes reais no celular, com a caixa de pergunta acima das perguntas sugeridas.](docs/captures/real-sources-mobile-en.png) |

[![Escavadeira PX-210 em 3D com dez peças numeradas. A vedação do motor de giro está selecionada e o painel mostra 210 N·m, o aviso de segurança e o trecho do manual.](docs/captures/machine-3d.png)](https://ambern.dev/graphrag/machine3d/)

*O site é só em inglês. Capturas de uma cópia local do site, menos a da máquina 3D, feita no endereço público. A página Fontes reais aparece antes de qualquer pergunta ser enviada.* [Detalhes das capturas](docs/captures/README.md)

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
    V -->|palavra desconhecida| C["Pedir a confirmação do bloqueio"]
```

[Arquitetura](docs/ARCHITECTURE.md) · [Decisões de projeto](docs/DECISIONS.md) · [Trava de segurança](docs/SAFETY.md)

## Resultados

Avaliei cada pergunta duas vezes: a primeira resposta e a resposta depois que a pessoa confirma o bloqueio da máquina.

| Teste reservado | Primeira resposta | Depois de confirmar | Valor de máquina errada |
|---|---:|---:|---:|
| Texto | 8/20 | 8/20 | 2/20 |
| Grafo | 11/20 | 16/20 | 0/20 |
| **Híbrido** | **11/20** | **19/20** | **0/20** |

O modo texto só cita valores nesta avaliação. Na API e na linha de comando ele nunca informa um. Essas 20 perguntas já eram conhecidas de rodadas anteriores, então o teste não é cego. As tabelas abaixo mostram só a primeira resposta. [Relatório completo](evals/results/round-3.md)

<!-- eval-results:start -->

Apenas os casos de desenvolvimento foram usados nos ajustes. Os casos de teste ficaram reservados.

Commit `1d8d208a6b375a628abeea1dcfb7a437efbced60`

### Resultado principal · teste reservado (`test`)

| Modo | Acertos | Recall@5 | Valor de máquina errada | Recusas corretas | Recusas indevidas |
|---|---:|---:|---:|---:|---:|
| Texto | 8/20 | 0.733 | 2/20 | 5/6 | 5/14 |
| Grafo | 11/20 | 0.733 | 0/20 | 5/6 | 8/14 |
| Híbrido | 11/20 | 0.933 | 0/20 | 5/6 | 8/14 |

### Desenvolvimento (`dev`)

| Modo | Acertos | Recall@5 | Valor de máquina errada | Recusas corretas | Recusas indevidas |
|---|---:|---:|---:|---:|---:|
| Texto | 7/20 | 0.867 | 0/20 | 4/6 | 7/14 |
| Grafo | 11/20 | 0.867 | 0/20 | 5/6 | 8/14 |
| Híbrido | 12/20 | 1.000 | 0/20 | 6/6 | 8/14 |

<!-- eval-results:end -->

O [protocolo de avaliação](docs/EVALS.md) explica a nota, as rodadas anteriores e a pergunta que o híbrido ainda erra.

## Limites conhecidos

| Área | Hoje | Próximo passo |
|---|---|---|
| Pedidos perigosos | Quando a pessoa confirma o bloqueio, o sistema confia nela e pode não perceber um aviso de perigo escrito de outro jeito. Com a confirmação, [344 de 825 perguntas perigosas novas](docs/EVALS.md#safety-phrasing-check) (42%) ainda mostraram um valor. Sem ela, 0 de 3.267. | Reconhecer mais avisos de perigo depois da confirmação. |
| Jeito de perguntar | Perguntas curtas e diretas funcionam melhor. Palavras desconhecidas levam ao passo de confirmação. | Pedir a série que falta em vez de recusar. |
| Busca vetorial | Implementada no PostgreSQL. A contribuição não foi medida. | Mesmos casos, com e sem vetores. |
| Entrada | Só texto estruturado. Sem fotos, vídeos ou páginas escaneadas. | Tabelas de manuais escaneados. |
| Demo no ar | Máquina fictícia: só perguntas prontas. Página Fontes reais: perguntas livres, com limite por dia. | — |

O sistema não verifica a máquina. Ele só registra o que a pessoa declara e não substitui o bloqueio e etiquetagem nem o manual de serviço.

## Como rodar

Você precisa de Python 3.13, [uv](https://docs.astral.sh/uv/), Make e Docker Compose v2.

```sh
make demo   # PostgreSQL temporário, carrega os manuais e faz as duas perguntas
make test   # testes
make eval   # 20 casos de desenvolvimento, sem banco
make site   # a demo no navegador em http://127.0.0.1:8000, sem banco
```

![Saída do terminal para a falha E42 nas PX-210 de números de série 4200 e 5200, com o torque e a fonte de cada resposta.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

## Repositório

| Pasta | Conteúdo |
|---|---|
| `src/equip` | Importação, busca, resposta, verificador, API e linha de comando |
| `web`, `webdemo` | Páginas da demo e a API só de leitura |
| `migrations` | Esquema PostgreSQL de seções, vetores e ligações do grafo |
| `data` | Manuais, boletins, peças e relatos de campo sintéticos |
| `evals` | Casos, corretores e resultados salvos |
| `docs` | [Arquitetura](docs/ARCHITECTURE.md), [decisões](docs/DECISIONS.md), [trava de segurança](docs/SAFETY.md), [API](docs/API.md), [avaliação](docs/EVALS.md), [implantação](docs/DEPLOY.md) |

## Como construí

Comecei em dezembro de 2026 com um [exemplo em SQL](tests/fixtures/mini.sql) que reunia os dois torques no mesmo parágrafo. Usei agentes de código para desenvolver a importação, a busca, a verificação e a avaliação a partir de um contrato comum.

**Vinicius Fernandes** · [vinicius@ambern.dev](mailto:vinicius@ambern.dev) · [ambern.dev](https://ambern.dev)
