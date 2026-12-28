-- Contrato congelado. Mudou? Avise todos os executores e suba CONTRACT_VERSION.
-- O caminho pelo grafo (expand_graph) foi rodado pelo Claude em PostgreSQL 16 sem as colunas de vetor.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documents (
  id text PRIMARY KEY,                -- 'service-manual-px210'
  kind text NOT NULL CHECK (kind IN ('service_manual','parts_catalog','service_bulletin','field_report')),
  title text NOT NULL, revision text NOT NULL, effective date NOT NULL,
  access text NOT NULL DEFAULT 'dealer' CHECK (access IN ('public','dealer','internal')));

CREATE TABLE sections (
  id text PRIMARY KEY,                -- 'service-manual-px210#swing-motor-seal'
  document_id text NOT NULL REFERENCES documents(id),
  heading text NOT NULL, body text NOT NULL,
  status text NOT NULL CHECK (status IN ('current','superseded')),
  models text[] NOT NULL,
  embedding vector(384),
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', heading || '. ' || body)) STORED);
CREATE INDEX sections_tsv ON sections USING gin (tsv);
CREATE INDEX sections_embedding ON sections USING hnsw (embedding vector_cosine_ops);

CREATE TABLE nodes (
  id text PRIMARY KEY,                -- 'fault:E42', 'cause:worn-swing-seal', 'part:PX-7731-B'
  kind text NOT NULL CHECK (kind IN
    ('fault_code','symptom','cause','component','procedure','tool','spec','part','safety')),
  name text NOT NULL,
  aliases text[] NOT NULL DEFAULT '{}',
  props jsonb NOT NULL DEFAULT '{}'); -- spec: {"quantity":"torque","value":245,"unit":"N·m"}

CREATE TABLE edges (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  src text NOT NULL REFERENCES nodes(id),
  rel text NOT NULL CHECK (rel IN
    ('INDICATES','LOCATED_IN','FIXED_BY','REQUIRES_TOOL','HAS_SPEC','USES_PART','REQUIRES_SAFETY','SUPERSEDED_BY')),
  dst text NOT NULL REFERENCES nodes(id),
  model text NOT NULL,                -- 'PX-210'
  serials int4range NOT NULL,         -- '[5000,)' = serial break
  section_id text NOT NULL REFERENCES sections(id),   -- no edge without a source
  UNIQUE (src, rel, dst, model, serials, section_id));
CREATE INDEX edges_walk ON edges (src, rel);

CREATE TABLE field_reports (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  model text NOT NULL, serial int NOT NULL,
  symptom_id text NOT NULL REFERENCES nodes(id), cause_id text NOT NULL REFERENCES nodes(id),
  procedure_id text NOT NULL REFERENCES nodes(id),
  fixed boolean NOT NULL, note text NOT NULL CHECK (length(note) <= 1000),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','verified','rejected')),
  reviewed_by text, reviewed_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (status = 'pending' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)));

-- Walks only along allowed relations, for one machine, using current sources. Never loops.
-- PostgreSQL produces rows breadth first here, but SQL does not promise it:
-- hit_budget = true must be shown to the caller, never hidden.
CREATE FUNCTION expand_graph(seeds text[], p_model text, p_serial int, rels text[], p_access text[],
                             max_depth int DEFAULT 6, budget int DEFAULT 200)
RETURNS TABLE (node text, depth int, edge_ids bigint[], trail text[], hit_budget boolean)
LANGUAGE sql STABLE AS $$
  WITH RECURSIVE walk AS (
    SELECT n.id AS node, 0 AS depth, '{}'::bigint[] AS edge_ids, ARRAY[n.id] AS trail
    FROM nodes n WHERE n.id = ANY (seeds)
    UNION ALL
    SELECT e.dst, w.depth + 1, w.edge_ids || e.id, w.trail || e.dst
    FROM walk w
    JOIN edges e ON e.src = w.node
    JOIN sections s ON s.id = e.section_id
    JOIN documents d ON d.id = s.document_id
    WHERE w.depth < max_depth AND e.rel = ANY (rels)
      AND e.model = p_model AND e.serials @> p_serial
      AND s.status = 'current' AND d.access = ANY (p_access)
      AND NOT e.dst = ANY (w.trail)
  ), capped AS (SELECT * FROM walk LIMIT budget + 1)
  SELECT node, depth, edge_ids, trail, (SELECT count(*) > budget FROM capped)
  FROM capped ORDER BY depth, trail LIMIT budget
$$;
