# Retrieval decisions

The choices below explain the intended flow. The [SQL schema](../migrations/001_init.sql) defines the storage and traversal rules. The [Python contract](../src/equip/schemas.py) defines the evidence passed to the composer.

| Decision | Alternative considered | Why, and what it costs |
|---|---|---|
| Keep documents, vectors and the graph in PostgreSQL | Separate graph database such as Neo4j | A recursive query can join each edge to the section that supports it in the same transaction. We own the traversal limits and cycle handling. Revisit Neo4j if long shortest-path queries dominate a measured workload. |
| Parse structured manual blocks deterministically | Extract facts with a language model | A failed parse can identify the offending source line. Supporting a new table format requires an explicit parser change. |
| Compose the first answers with a template | Generate free-form prose | A fixed template makes unsupported values easier to detect and runs locally. It gives up flexibility in phrasing and question coverage. |
| Filter each edge by model and serial in SQL | Put the serial in the search query alone | A section can contain both specifications. The lower bound is inclusive and the upper bound exclusive. An open upper bound admits later serials. Maintaining ranges adds work at ingestion. |
| Derive confidence from evidence | Use a model score | A complete path, its cited section found independently by text search, and a verified repair for the cause on this model support high confidence. A complete path lacking corroboration gives medium. Text alone gives low and cannot support a torque or part claim. Sparse field reports limit the highest rating. |
| Refuse conflicting current sources | Prefer the highest-ranked source | A ranking cannot resolve a disagreement in two applicable manuals. Surface both permitted sources for review. The technician must wait for the discrepancy to be resolved. |

In contract v2, each path step carries its own applicability and section ID. Verified repair counts are keyed by cause. A pending report cannot increase confidence. Each returned quote still has to occur in its cited section.

Contract v3 accepts the names `machine_model`, `serial_number` and `clearance` on an ask. When clearance is omitted, the local reader uses public and dealer access. An empty clearance stays empty. The HTTP API uses the access of the authenticated profile. `Answer.refused` is true when the status is refused.
