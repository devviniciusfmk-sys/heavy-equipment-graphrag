# Heavy Equipment GraphRAG

Montei esta demonstração para responder a uma pergunta de oficina: qual especificação vale para esta máquina? A Pampa Ironworks é fictícia. Os manuais são sintéticos e não contêm dados de clientes. **Não use esses valores em uma máquina real.**

[English](README.md) · [Relatório visual](docs/site/index.html)

## Do sintoma à fonte

“Qual é o torque indicado no manual da PX-210 para a vedação do motor de giro?” Na base de exemplo, a falha E42 leva à causa, a causa ao procedimento e o procedimento à especificação. O mesmo parágrafo contém os dois torques. Para escolher entre eles, é preciso saber a série.

A captura real do terminal com pergunta, caminho e citação depende da demo integrada. [Roteiro de gravação](docs/DEMO.md)

| Mesma pergunta para a PX-210 | Torque gravado pelo script de dados sintéticos |
|---|---|
| Série 4200 | 210 N·m |
| Série 5200 | 245 N·m |

A segunda faixa começa na série 5000. Os valores vêm do [script SQL de exemplo](tests/fixtures/mini.sql).

## Avaliação

| Comparação | Resultado gerado |
|---|---|
| Texto, grafo e híbrido nos mesmos casos | Rode `make eval` e `make report` para gerar a comparação em desenvolvimento |

A avaliação separa o erro em que a resposta traz um valor de outra máquina. Com o texto montado por um modelo fixo de resposta, ela mede a busca, a verificação e a recusa. A fase atual dispensa modelos de linguagem. [Protocolo de avaliação](docs/EVALS.md)

## Uso local

```sh
make demo
```

Instale uv, Python 3.13, Make e Docker Compose v2. Na primeira execução, `make demo` pode baixar a imagem do banco e as dependências Python nas versões do projeto. A demo cria um PostgreSQL temporário, carrega os manuais, faz a mesma pergunta para as duas séries e remove o banco ao sair. Rode `make eval` e depois `make report` para avaliar os 20 casos de desenvolvimento. Com DATABASE_URL ausente, a busca em memória usa o acervo completo e o compositor verificado funciona offline. Abra o relatório em `artifacts/dev/latest/report.md`.

## Arquitetura

A busca por palavras e vetores localiza as seções candidatas. No PostgreSQL, cada ligação do grafo tem fonte, modelo e faixa de série. O verificador previsto confere citações, valores, caminho e avisos obrigatórios antes de liberar a resposta. Quando falta a série ou há conflito entre fontes vigentes, o técnico recebe o motivo da recusa. [Decisões](docs/DECISIONS.md)

## Limites

A demo usa manuais sintéticos estruturados. A fase atual cobre texto estruturado. Fotos, vídeos e documentos escaneados ficam para outra fase. A hospedagem está no [plano de implantação](docs/DEPLOY.md).

## Como construí

Comecei em dezembro de 2026 com uma pergunta cuja resposta muda dentro de um mesmo parágrafo do manual. Usei agentes de código para trabalhar em blocos separados com um contrato comum. A próxima comprovação depende da execução dos blocos integrados.
