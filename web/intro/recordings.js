// The same evidence drives the panel, document textures and the 3D labels.
function requireEvidence(condition) {
  if (!condition) throw new Error('Incomplete service demonstration recording')
}

function readAnswer(recorded, key, start) {
  const { request, response } = recorded.answers[key]
  const { machine } = request
  const path = response.paths.find(item => item.ends_at.startsWith('spec:'))
  const steps = path.steps
  const ids = [steps[0].src, ...steps.map(step => step.dst)]
  const names = ids.map(id => response.names[id])
  const relations = ['INDICATES', 'FIXED_BY', 'HAS_SPEC']
  requireEvidence(response.status === 'answered' && names.every(Boolean))
  requireEvidence(steps.length === 3 && ids[0] === start && ids[3] === path.ends_at)
  requireEvidence(steps.every((step, i) =>
    step.src === ids[i] && step.rel === relations[i] && step.model === machine.model &&
    step.serial_from <= machine.serial && (!step.serial_to || machine.serial < step.serial_to) &&
    recorded.sections[step.section_id]))
  const step = steps.at(-1)
  const source = recorded.sections[step.section_id]
  const citation = response.citations.find(c => c.section_id === source.id && c.quote.includes('N·m'))
  const quote = citation?.quote
  const value = quote?.match(/\d+(?:\.\d+)? N·m/)?.[0]
  requireEvidence(value && source.body.includes(quote) && response.text.includes(value))
  requireEvidence(response.safety.includes('Safety: hydraulic lockout.'))
  return { machine, ids, names, step, source, quote, value }
}

export function prepare(recorded, { six, seven }) {
  const first = readAnswer(recorded, 'swing-seal@px210-4200', 'fault:E42')
  const next = readAnswer(recorded, 'swing-seal@px210-5200', 'fault:E42')
  const symptom = readAnswer(recorded, 'slow-swing@px210-4200', 'symptom:slow-swing')
  requireEvidence(first.machine.serial === 4200 && next.machine.serial === 5200)
  requireEvidence(first.machine.model === next.machine.model && first.step.serial_to === next.step.serial_from)
  requireEvidence(first.ids.slice(0, 3).every((id, i) => next.ids[i] === id))
  // The field report starts at the symptom. It does not say the fault code was observed.
  requireEvidence(first.ids.slice(1).every((id, i) => symptom.ids[i + 1] === id))
  const refusal = six.answers.unconfirmed.response.text
  for (const key of ['unconfirmed', 'confirmed']) {
    const { request, response } = six.answers[key]
    requireEvidence(request.machine.serial === first.machine.serial && request.machine.model === first.machine.model)
    requireEvidence(request.lockout_confirmed === (key === 'confirmed') && request.question.includes('engine running'))
    requireEvidence(refusal && response.text === refusal && response.status === 'refused' &&
      response.refusal === 'unsafe_request' && !response.citations.length && !response.paths.length)
  }
  const { report, training_card: card } = seven.fixture
  const data = card.data
  requireEvidence(report.status === 'verified' && report.reviewed_by && report.fixed && report.note)
  requireEvidence(card.status_code === 200 && data.id === report.id &&
    data.model === first.machine.model && data.serial === first.machine.serial &&
    data.symptom_id === symptom.ids[0] && data.cause_id === symptom.ids[1] &&
    data.procedure_id === symptom.ids[2] && data.sources.length === 1 &&
    data.sources[0] === first.source.id && seven.sources[0].id === first.source.id)
  return { answers: [first, next], symptom, refusal, report }
}

export function labels(answer, lang) {
  if (lang !== 'pt') return answer.names
  const { step, names } = answer
  const torque = step.serial_to
    ? 'Torque para séries abaixo de ' + step.serial_to
    : 'Torque a partir da série ' + step.serial_from
  return [names[0], 'Retentor de giro gasto', 'Trocar o retentor de giro', torque]
}

export function sectionTitle(answer, lang) {
  if (lang !== 'pt') return answer.source.heading
  return answer.step.serial_to ? 'Retentor do motor de giro' : 'Torque do retentor de giro'
}
