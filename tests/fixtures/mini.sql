-- Mini fixture for one machine and ten nodes. Apply after migrations/001_init.sql.
-- Manufacturer: Pampa Ironworks. Synthetic. Every edge cites a section.

INSERT INTO documents (id, kind, title, revision, effective, access)
VALUES (
  'service-manual-px210',
  'service_manual',
  'Pampa Ironworks PX-210 service manual',
  'A',
  DATE '2026-01-15',
  'dealer'
);

INSERT INTO sections (id, document_id, heading, body, status, models)
VALUES (
  'service-manual-px210#swing-motor-seal',
  'service-manual-px210',
  'Swing motor seal',
  'Applies to the PX-210. Fault E42 and a slow swing indicate a worn swing seal on the swing motor. Before serial 5000 the seal torque is 210 N·m. From serial 5000 the seal torque is 245 N·m. The step uses part PX-7731-B and a seal driver. Lock out the hydraulic circuit first.',
  'current',
  ARRAY['PX-210']
);

INSERT INTO nodes (id, kind, name, props) VALUES
  ('fault:E42', 'fault_code', 'E42', '{}'::jsonb),
  ('symptom:slow-swing', 'symptom', 'Slow swing', '{}'::jsonb),
  ('cause:worn-swing-seal', 'cause', 'Worn swing seal', '{}'::jsonb),
  ('component:swing-motor', 'component', 'Swing motor', '{}'::jsonb),
  ('procedure:replace-swing-seal', 'procedure', 'Replace the swing seal', '{}'::jsonb),
  ('tool:seal-driver', 'tool', 'Seal driver', '{}'::jsonb),
  (
    'spec:swing-torque-before-5000',
    'spec',
    'Swing seal torque before serial 5000',
    '{"quantity":"torque","value":210,"unit":"N·m"}'::jsonb
  ),
  (
    'spec:swing-torque-from-5000',
    'spec',
    'Swing seal torque from serial 5000',
    '{"quantity":"torque","value":245,"unit":"N·m"}'::jsonb
  ),
  ('part:PX-7731-B', 'part', 'PX-7731-B', '{}'::jsonb),
  ('safety:hydraulic-lockout', 'safety', 'Hydraulic lockout', '{}'::jsonb);

INSERT INTO edges (src, rel, dst, model, serials, section_id) VALUES
  (
    'fault:E42',
    'INDICATES',
    'cause:worn-swing-seal',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'symptom:slow-swing',
    'INDICATES',
    'cause:worn-swing-seal',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'cause:worn-swing-seal',
    'LOCATED_IN',
    'component:swing-motor',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'cause:worn-swing-seal',
    'FIXED_BY',
    'procedure:replace-swing-seal',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'procedure:replace-swing-seal',
    'REQUIRES_TOOL',
    'tool:seal-driver',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'procedure:replace-swing-seal',
    'HAS_SPEC',
    'spec:swing-torque-before-5000',
    'PX-210',
    '[1,5000)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'procedure:replace-swing-seal',
    'HAS_SPEC',
    'spec:swing-torque-from-5000',
    'PX-210',
    '[5000,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'procedure:replace-swing-seal',
    'USES_PART',
    'part:PX-7731-B',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  ),
  (
    'procedure:replace-swing-seal',
    'REQUIRES_SAFETY',
    'safety:hydraulic-lockout',
    'PX-210',
    '[1,)'::int4range,
    'service-manual-px210#swing-motor-seal'
  );
