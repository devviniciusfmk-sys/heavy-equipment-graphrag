# From a workshop question to a cited answer

The PX-210 demo asks about fault E42 for two serials. The question stays the same, but the applicable document changes. The service manual gives the torque for the earlier series and refers the reader to a bulletin for the later one. Follow the [manual](../data/manuals/px210/service-b.md) and the [bulletin](../data/manuals/px210/bulletin.md) to compare the source passages.

```mermaid
flowchart TD
    Q["Question, machine model and serial"] --> S["Limit sources by access and applicability"]
    S -->|text or hybrid| K["Rank passages by keywords"]
    S -->|graph or hybrid| G["Follow applicable graph links for routed questions"]
    K -->|hybrid seeds| G
    K --> E["Retrieved evidence"]
    G --> E
    E --> F["Focus on evidence for the question"]
    F --> P{"Prechecks allow an answer?"}
    P -->|No| R["Refuse with a reason"]
    P -->|Yes| A["Draft answer with a fixed template"]
    A --> V{"Does the draft pass verification?"}
    V -->|Yes| O["Return the answer and citations"]
    V -->|No| R
```

## Search and graph

The PostgreSQL retriever first selects current sections visible to the caller for the requested machine. It restricts graph links by model and serial range. Text mode ranks passages by keyword. Graph mode starts from matching nodes such as E42. In hybrid mode, text hits can also supply starting nodes. Routes that need a relationship expand the graph within a traversal budget. The integrated evaluation uses keywords for its text component. The PostgreSQL adapter also supports a separately configured vector search. [Retriever](../src/equip/retrieval/postgres.py) · [Mode selection and traversal](../src/equip/retrieval/engine.py)

## Focus, compose and verify

A search can return several paths through the same section. For E42, the focus step keeps whole paths starting at that fault. A question about a part code instead selects its replacement chain. This lets the composer use evidence about the requested repair. [Evidence selection](../src/equip/answer/focus.py)

Before drafting, the composer checks whether it has enough applicable evidence and whether current sources conflict. A refusal includes a reason. Otherwise the template builds a candidate from the selected evidence. The verifier checks quotations, values and units, paths, safety notices and confidence against that evidence. A failed check returns a refusal. [Composer](../src/equip/answer/template.py) · [Verifier](../src/equip/answer/verify.py)

## Read the demo output

`make demo` runs the two serials in graph mode. Read the serial first, then compare the answer with the quoted section and follow the printed path from fault to cause, procedure and specification. [Demo script](../scripts/demo.py) · [Recording guide](DEMO.md)
