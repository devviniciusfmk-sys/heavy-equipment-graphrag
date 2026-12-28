"""Use the frozen expand_graph function and optional, precomputed local embeddings."""

import math
from collections.abc import Callable, Sequence

import psycopg

from equip.retrieval.engine import Node, Snapshot, retrieve
from equip.retrieval.graph import path_step_from_edge
from equip.retrieval.repairs import VERIFIED_REPAIRS_SQL
from equip.schemas import AskRequest, Evidence, PathStep, SectionHit


class PostgresRetriever:
    def __init__(
        self, dsn: str, embed: Callable[[str], Sequence[float]] | None = None, budget: int = 200
    ):
        if not 1 <= budget <= 200:
            raise ValueError("budget must be between 1 and 200")
        self.dsn = dsn
        self.embed = embed
        self.budget = budget

    def retrieve(self, request: AskRequest, access: list[str]) -> Evidence:
        model = (request.machine.model or "").upper()
        serial = request.machine.serial
        data = Snapshot()
        if not model or serial is None or not access:
            return retrieve(request, data, self.budget)
        with psycopg.connect(self.dsn) as conn, conn.cursor() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            cur.execute(
                """
                SELECT s.id,s.heading,s.body FROM sections s JOIN documents d ON d.id=s.document_id
                WHERE %s=ANY(s.models) AND s.status='current' AND d.access=ANY(%s)
                AND (NOT EXISTS (SELECT FROM edges e WHERE e.section_id=s.id AND e.model=%s)
                OR EXISTS (SELECT FROM edges e WHERE e.section_id=s.id AND e.model=%s AND e.serials @> %s::int))
                ORDER BY s.id
            """,
                (model, access, model, model, serial),
            )
            for sid, heading, body in cur.fetchall():
                data.sections[sid] = SectionHit(
                    section_id=sid, heading=heading, body=body, found_by=[], score=0
                )
            cur.execute(
                """SELECT id,src,rel,dst,section_id,model,serials::text FROM edges
                WHERE section_id=ANY(%s) AND model=%s AND serials @> %s::int ORDER BY id""",
                (list(data.sections), model, serial),
            )
            for i, src, rel, dst, sid, m, r in cur.fetchall():
                data.edges.append(
                    path_step_from_edge(
                        edge_id=i, src=src, rel=rel, dst=dst, section_id=sid, model=m, serials=r
                    )
                )
            ids = sorted({k for e in data.edges for k in (e.src, e.dst)})
            cur.execute(
                "SELECT id,kind,name,aliases,props FROM nodes WHERE id=ANY(%s) ORDER BY id", (ids,)
            )
            for key, kind, name, aliases, props in cur.fetchall():
                data.nodes[key] = Node(
                    kind, name, tuple(aliases), props.get("value"), props.get("unit")
                )
            cur.execute(VERIFIED_REPAIRS_SQL, (model,))
            data.repairs = dict(cur.fetchall())
            ranked = []
            if request.mode != "graph":
                cur.execute(
                    """
                    WITH q AS (
                        SELECT to_tsquery('english', string_agg(quote_literal(word), ' | ')) AS terms
                        FROM unnest(tsvector_to_array(to_tsvector('english',%s))) AS words(word)
                    )
                    SELECT id FROM sections, q WHERE id=ANY(%s) AND tsv @@ q.terms
                    ORDER BY ts_rank(tsv,q.terms) DESC,id LIMIT 5
                """,
                    (request.question, list(data.sections)),
                )
                ranked = [row[0] for row in cur.fetchall()]
            vectors = []
            if self.embed and request.mode != "graph":
                values = [float(v) for v in self.embed(request.question)]
                if len(values) != 384 or not all(math.isfinite(v) for v in values):
                    raise ValueError("expected 384 finite embedding values")
                cur.execute(
                    """SELECT id FROM sections WHERE id=ANY(%s) AND embedding IS NOT NULL
                    ORDER BY embedding <=> %s::vector,id LIMIT 5""",
                    (list(data.sections), str(values)),
                )
                vectors = [row[0] for row in cur.fetchall()]
            steps = {e.edge_id: e for e in data.edges}

            def expand(seeds: list[str]) -> tuple[list[list[PathStep]], bool]:
                rels = sorted({e.rel for e in data.edges})
                cur.execute(
                    """SELECT edge_ids,hit_budget FROM expand_graph(%s,%s,%s::int,%s,%s,6,%s)""",
                    (seeds, model, serial, rels, access, self.budget),
                )
                paths = []
                truncated = False
                for edge_ids, hit_budget in cur.fetchall():
                    truncated |= hit_budget
                    if edge_ids and all(i in steps for i in edge_ids):
                        paths.append([steps[i] for i in edge_ids])
                return paths, truncated

            return retrieve(request, data, self.budget, vectors, expand, ranked)
