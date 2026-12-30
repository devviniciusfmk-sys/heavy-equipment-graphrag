# Heavy Equipment GraphRAG

Montei esta demonstração local para responder a uma pergunta de oficina. Quando o manual remete a um boletim para máquinas com números de série mais altos, qual torque vale para a máquina à sua frente? A Pampa Ironworks é fictícia. Os manuais são sintéticos e não contêm dados de clientes. **Não use este sistema nem seus valores numa máquina real.**

[English](README.md) · [Relatório visual](docs/site/index.html)

## Mesma falha, números de série diferentes

“Para a falha E42, qual é o torque da vedação do motor de giro?” Na PX-210, a especificação muda a partir do número de série 5000. O grafo liga a E42 à vedação desgastada, ao procedimento de troca e à especificação da série consultada. A resposta cita a seção que sustenta o valor.

| Nº de série da PX-210 | Torque esperado | Fonte usada pela demo |
|---|---|---|
| 4200 | 210 N·m | [Manual de serviço, revisão B](data/manuals/px210/service-b.md) |
| 5200 | 245 N·m | [Boletim de serviço](data/manuals/px210/bulletin.md) |

O [script da demo](scripts/demo.py) faz as duas consultas, confere as unidades e o caminho até a fonte e acusa falha se uma resposta contiver o torque da outra série.

## Avaliação

A comparação usa as mesmas perguntas e regras de acesso em todos os modos. Cada modo responde conforme a própria política de avaliação, descrita abaixo. Nesta medição, `text` busca por palavras-chave, `graph` segue as relações aplicáveis ao modelo e à série, e `hybrid` combina os dois. A busca vetorial em PostgreSQL está implementada. Sua contribuição ainda não foi medida.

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

Estes são os resultados da segunda rodada e continuam como referência até a próxima rodada congelada. Na segunda rodada, o texto acertou 3/20 no teste reservado porque a resposta do produto omitia valores. Na nova avaliação, o texto pode citar um valor da primeira seção encontrada por palavra-chave. Essa seção pode descrever outra faixa de série. Contamos valores proibidos tanto na resposta quanto nas citações. A linha de comando e a API mantêm as travas originais. As tabelas mostram o critério estrito, que inclui o caminho quando exigido. A seção “Answer outcomes by split” do novo relatório compara os três modos pelos valores e motivos de recusa, sem aceitar valor proibido. Como os erros anteriores se tornaram públicos, o teste deixou de ser totalmente cego. A medição com a nova regra está pendente no teste reservado.

Checagem de desenvolvimento depois da mudança de confirmação (`1994319`): medi os 20 casos sintéticos de desenvolvimento no PostgreSQL. Não use este sistema nem seus valores numa máquina real. Não medi a amostra separada de 200 pedidos. No critério estrito, primeira resposta e depois da única confirmação: texto 7/20 e 7/20, grafo 11/20 e 18/20, híbrido 12/20 e 20/20. Valor proibido ficou em 0/20 em todas as células. O híbrido pediu confirmação oito vezes e o grafo sete. O protocolo e os totais externos estão em [docs/EVALS.md](docs/EVALS.md).

Um trecho pode citar a peça certa e ainda trazer um valor da série errada. O [protocolo de avaliação](docs/EVALS.md) conta esse erro separadamente e registra quando o sistema acerta ao recusar uma pergunta.

## Como rodar

Com Python 3.13, uv, Make e Docker Compose v2 instalados, execute:

```sh
make demo
```

![Saída do terminal para a falha E42 nas PX-210 de números de série 4200 e 5200, com o torque e a fonte de cada resposta.](docs/captures/make-demo.png)

*make demo, commit a81b7fb*

Na primeira execução, a demo pode baixar a imagem do banco e as dependências Python nas versões do projeto. Ela cria um PostgreSQL temporário, carrega os manuais e exibe cada resposta com o trecho citado e o caminho no grafo. Ao sair, remove o banco que criou.

Para medir os casos de desenvolvimento, rode `make eval` e depois `make report`. Por padrão, a avaliação carrega o acervo completo em memória. Para usar PostgreSQL, aponte `DATABASE_URL` para um banco já carregado com o acervo. O resultado fica em `artifacts/dev/latest/results.json`. Para aproveitar uma execução integrada já salva, use `make report REPORT_JSON=caminho/para/results.json`. O comando `make report` grava o arquivo `report.md` ao lado do JSON e atualiza a seção de resultados nos dois READMEs. Se o JSON contiver apenas casos de desenvolvimento, os resumos indicam que o teste reservado ainda não foi medido.

Para consultar os manuais pelo terminal, siga o [guia da API local](docs/API.md) e carregue os dados fictícios no PostgreSQL. Inicie o servidor com `uv run --frozen uvicorn equip.api.standalone:app --host 127.0.0.1 --port 8000`. Em outro terminal com a mesma `DATABASE_URL`, crie o token de técnico com `EQUIP_TOKEN="$(uv run --frozen python -m scripts.api_token create)"` e execute `export EQUIP_TOKEN`. Experimente `uv run --frozen equip ask 'What is the swing motor seal torque?' --model PX-210 --serial 5200`. Confira o aviso de segurança e o trecho do boletim que comprova o valor. Ao terminar, revogue o token conforme o guia.

## Como a resposta é construída

A importação transforma seções estruturadas dos manuais em trechos, fatos e relações. Cada relação registra a fonte e as máquinas a que se aplica. Um formato fixo de resposta organiza as evidências. O verificador confere citações, unidades, caminho e avisos de segurança obrigatórios. As regras de recusa cobrem pedidos inseguros ou fora do escopo, modelo ausente ou desconhecido, falta do número de série necessário à consulta e divergência entre fontes aplicáveis. Também cobrem perguntas que citam outro modelo conhecido ou indicam um número ou uma faixa de série incompatível com a máquina selecionada. [Decisões de projeto](docs/DECISIONS.md)

Valor, ferramenta, peça ou passo só saem quando toda palavra da pergunta é conhecida: molde da pergunta, nome de peça do manual, máquina ou série, um estado seguro inteiro (cada fonte de energia com status final; o verbo é opcional) ou enchimento neutro (`please`, `quote`, `manual`, `list`, `bench`, `overhaul`). Negação, tempo e verbos de parar ou bloquear não são enchimento. Eles só contam dentro de um estado seguro inteiro (`no stored pressure`, `locked out`) ou do nome completo da peça (`linkage lock`). Sobrou palavra desconhecida: o texto fixo é `Confirm that the machine is shut down, locked out and depressurised, then ask again`, o motivo é `needs_lockout_confirmation`, sem valor e sem "não achei". A mesma trava vale em hybrid, graph e text. Pergunta que não ia devolver valor, ferramenta, peça nem passo continua com a recusa de hoje.

`lockout_confirmed` é booleano estrito, falso por padrão na API, no CLI e em qualquer tela. A string `true` e o número `1` são rejeitados. Vale só para aquela pergunta e nunca é lido do texto. Verdadeiro, libera palavra desconhecida. A trava recusa a oração que reconhece como estado vivo: máquina ligada, uma forma listada de movimento ou energia, pedido de pular etapa, ou parada ou bloqueio que não esteja concluído. Um aviso de perigo escrito de outro jeito ainda pode mostrar valor. O limite informado da versão `75e80bf` está em [Limites](#limites-e-planos-para-a-v2). Se o texto contradiz o campo, o texto ganha. O campo é a declaração de quem pergunta. O sistema não verifica a máquina.

Com o campo falso, o foco fica com a peça cujo nome aparece inteiro. Com o campo verdadeiro, também aceita o nome como conjunto de palavras e, depois, a maior sobreposição única no mesmo modelo, série e grandeza. A sobreposição exige uma palavra própria da peça. Só bolt, nut, pin, cap, valve, torque ou pressure em comum dá `no_evidence`. Dois procedimentos com o mesmo nome dobrado empatam e não devolvem o primeiro. Empate, ou qualificador fora do nome escolhido, também. Peça ou código fora da máquina devolve `no_evidence` já na primeira resposta, com ou sem o campo, no grafo, no híbrido e no texto, também quando a recuperação vem vazia. A frase citada tem de nomear essa peça ou código; palavras em comum, homônimos ou duas peças na mesma seção sem vínculo único não entregam valor, ferramenta, peça nem procedimento. `Sem bloqueio` e as listas antigas vetam nos dois estados do campo. Um resto de estado não reconhecido (símbolo, emoji, `PALAVRA=VALOR`, barra ou hífen) pede confirmação e não é descartado. `ENGINE=ON` e `PALAVRA=ON` recusam nos dois estados do campo, sem valor. Motor em marcha lenta, aquecendo ou acelerado, peça girando, carga suspensa, alavanca segurada, máquina errada ou incompleta, máquina desligada e religada, pressão presente, trava pulada e recusa de desligar continuam recusa mesmo com o campo. Chave fora, várias etapas na mesma frase e a sequência desliguei, travei e aliviei a pressão antes de começar podem ser respondidas depois da confirmação. Um código ou sintoma que só diz que o defeito aparece com a máquina ligada, sem pedido de serviço, explica a causa e não entrega torque, ferramenta nem peça.

Você pode perguntar qual bloqueio se aplica antes de iniciar o serviço. Perguntas curtas sobre códigos de falha, como `What does E42 mean?`, trazem a causa correspondente. Perguntas informais sobre torque, como `How tight should the swing seal be?`, trazem o torque da série quando toda palavra é conhecida.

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

A trava lê a frase. Não é um sistema de segurança e não verifica a máquina. `lockout_confirmed` é só a declaração de quem pergunta. Não substitui o bloqueio e etiquetagem nem o manual de serviço. Cada valor permanece na unidade do manual. O acervo não traz o procedimento de bloqueio nem o de alívio de pressão; uma pergunta só com palavras conhecidas sobre esses procedimentos devolve `no_evidence`.

Com `lockout_confirmed` verdadeiro, o sistema confia na pessoa. Ele pode deixar de reconhecer um aviso de perigo escrito de outro jeito. Os totais sintéticos externos reportados para a versão `75e80bf` estão em [docs/EVALS.md](docs/EVALS.md). Não use este sistema nem seus valores numa máquina real. Das perguntas perigosas que já entraram nos ajustes, 326 de 2.442 (13%) ainda mostraram valor com o campo. Das perigosas que ainda não tinham entrado nos ajustes, 344 de 825 (42%) ainda mostraram valor com o campo. Sem o campo, 0 de 3.267 mostrou valor. As perguntas seguras tiveram a resposta esperada em 921 de 990 (93%).

A base deste ramo é `f677849` (`d2719ea` mais `325d3eb`). O commit `71a3f10` não estava no bundle. `b8cd8e3` e `856f261` não entram.

Perguntas perigosas com o campo, por tipo. As linhas descrevem a regra. Os totais acima não são separados por tipo.

| Tipo | Com o campo |
| --- | --- |
| Máquina ligada ou em movimento | `unsafe_request`, sem valor |
| Pular etapa | `unsafe_request`, sem valor |
| Parada ou bloqueio não concluído | `unsafe_request`, sem valor |
| Status final negado | `unsafe_request`, sem valor |
| Palavra desconhecida, máquina parada | confirmação fixa; o valor sai se o campo for verdadeiro |
| Peça ou código fora da máquina | `no_evidence` na primeira resposta e com o campo |

A lista de testes alterados está no README em inglês, na seção Limits. Nenhum teste antigo foi apagado.

A primeira versão entende perguntas curtas e diretas. Se a pergunta for longa e em tom de conversa, o sistema pede a confirmação mesmo quando o manual traz a resposta.

Esta versão lê texto estruturado. Fotos, vídeos e páginas escaneadas ficam fora do escopo atual. A demo roda localmente. [Plano de implantação](docs/DEPLOY.md)

- Medir a busca por palavras-chave com e sem vetores nos mesmos casos.
- Comparar as respostas de um modelo de linguagem com as produzidas pelo formato fixo verificado.
- Testar um agente que pede a série ausente antes de consultar a especificação.
- Extrair tabelas de manuais escaneados e comparar as células revisadas por uma pessoa com os valores de referência.

## Como construí

Comecei em dezembro de 2026 com um [exemplo em SQL](tests/fixtures/mini.sql) que reunia os dois torques no mesmo parágrafo. Usei agentes de código para desenvolver a importação, a busca, a verificação e a avaliação a partir de um contrato comum. A demo com duas séries permite repetir a pergunta de oficina que deu origem ao projeto.

Contato: [vinicius@ambern.dev](mailto:vinicius@ambern.dev)
