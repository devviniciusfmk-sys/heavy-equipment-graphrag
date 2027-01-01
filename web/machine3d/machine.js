// A value is drawn only from `facts`, and only for a node allowed for the selected part.
// Numbers are never read out of the answer text.
import { $, getJSON, h, measured } from '../base.js'

const REFUSALS = {
  missing_model: 'Missing model',
  unknown_machine: 'Unknown machine',
  no_evidence: 'No evidence in the sources',
  out_of_scope: 'Out of scope',
  conflicting_sources: 'Conflicting sources',
  unsafe_request: 'Unsafe request',
  failed_verification: 'Failed verification'
}

let recording = Promise.resolve(null)
let map, model = null, pending = null, sequence = 0
const state = { part: null, serial: null, view: { kind: 'idle' } }

const label = part => part.name[0].toUpperCase() + part.name.slice(1)

function factFor(part, response) {
  if (response?.status !== 'answered' || !Array.isArray(response.facts)) return null
  const allowed = response.facts.filter(fact => part.nodes.includes(fact?.node_id))
  // Two allowed values at once is ambiguous, so neither is shown.
  if (allowed.length !== 1) return null
  const [fact] = allowed
  return Number.isFinite(fact.value) && typeof fact.unit === 'string' && fact.unit &&
    typeof fact.section_id === 'string' ? fact : null
}

// Clears the panel, cancels the request in flight and asks again for what is on screen.
async function ask() {
  const current = ++sequence
  pending?.abort()
  pending = null
  if (!state.part) return show({ kind: 'idle' })
  const part = state.part
  const controller = pending = new AbortController()
  const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8000)])
  show({ kind: 'loading' })
  const question = map.question.replace('{name}', part.name)
  let response, recorded = null, sections = null
  try {
    response = await getJSON('../v1/ask', {
      method: 'POST', signal, headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        question_id: `part-${part.key}`,
        machine: { model: map.model, serial: state.serial }
      })
    })
  } catch (error) {
    // 403: the server is up but has not opened this question.
    if (error.status === 403) {
      if (current === sequence) show({ kind: 'closed' })
      return
    }
    // No server (static hosting) or a failed one: only a recorded answer can be shown.
    const saved = await recording
    if (current !== sequence) return
    if (saved && !state.serial) return show({ kind: 'serial' })
    response = saved?.answers?.[`${part.key}|${state.serial}`]
    if (!response) return show({ kind: 'offline' })
    recorded = { question, serial: state.serial, commit: String(saved.commit ?? ''), busy: error.status === 429 }
    sections = saved.sections ?? {}
  }
  if (current !== sequence) return
  if (response.status === 'refused') {
    return show(response.refusal === 'missing_serial'
      ? { kind: 'serial' } : { kind: 'refused', reason: response.refusal, recorded })
  }
  const fact = factFor(part, response)
  if (!fact) return show({ kind: 'nodata', recorded })
  const section = sections ? sections[fact.section_id]
    : await getJSON('../v1/sections/' + encodeURIComponent(fact.section_id), { signal })
      .catch(() => null)
  if (current !== sequence) return
  show({ kind: 'value', response, fact, section, recorded })
}

function valueView({ response, fact, section }) {
  const quotes = (response.citations ?? []).filter(c => c.section_id === fact.section_id)
  const path = (response.paths ?? []).find(p => p.steps.some(step => step.dst === fact.node_id))
  const steps = path ? path.steps.slice(0, path.steps.findIndex(step => step.dst === fact.node_id) + 1) : []
  return [
    response.test_data === true && h('p', { class: 'testdata' },
      'TEST DATA · not an API answer'),
    response.safety?.length > 0 && h('div', { class: 'safety' },
      h('strong', { class: 'signal', lang: 'en' }, 'WARNING'), response.safety.map(line => h('p', { lang: 'en' }, line))),
    h('p', { class: 'value' }, measured(`${fact.value} ${fact.unit}`)),
    h('h3', {}, 'Manual excerpt'),
    section && h('p', { lang: 'en' },
      `${section.document_title} · rev. ${section.revision} · ${section.effective}`),
    section && h('p', { class: 'loc' }, section.heading),
    quotes.map(c => h('blockquote', { lang: 'en' }, c.quote)),
    h('h3', {}, 'Graph path'),
    steps.length
      ? h('ol', { lang: 'en' }, [steps[0].src, ...steps.map(step => step.dst)].map((node, i) =>
        h('li', {}, (i ? '→ ' : '') + node.split(':')[0] + ': ' +
          (response.names?.[node] ?? node.split(':').slice(1).join(':').replaceAll('-', ' ')))))
      : h('p', {}, 'No graph path for this answer.')
  ]
}

function panel(view) {
  switch (view.kind) {
    case 'idle': return [h('p', {}, 'Select a part.')]
    case 'loading': return [h('p', {}, 'Loading…')]
    case 'serial': return [h('p', { class: 'alert' }, 'Select a serial number.')]
    case 'nodata': return [h('p', { class: 'alert' }, 'No data.')]
    case 'closed': return [h('p', { class: 'alert' },
      'This question is not open.')]
    case 'offline': return [h('p', { class: 'alert' }, 'API unavailable.')]
    // The server text is left out, so a refusal never carries a number.
    case 'refused': return [h('p', { class: 'alert' }, 'Refused: ' +
      (REFUSALS[view.reason] ?? 'no reason given'))]
    case 'value': return valueView(view)
  }
}

// Says, in the main page's words, that the answer is a recording and of what.
function recordedNotes({ recorded }) {
  if (!recorded) return []
  const outage = recorded.busy
    ? 'Too many requests. Wait a moment and try again.' : 'API unavailable.'
  return [
    h('p', { class: 'alert' }, `${outage} Recorded example`),
    h('p', { class: 'loc recording' }, '“', h('span', { lang: 'en' }, recorded.question),
      `” · ${map.model} · serial ${recorded.serial} · commit ${recorded.commit.slice(0, 7)}`)
  ]
}

function summary(view) {
  const box = $('panel').cloneNode(true)
  box.querySelectorAll('h3, h3 ~ *').forEach(node => node.remove())
  const name = state.part ? label(state.part) + (state.serial ? `, serial ${state.serial}` : '') : ''
  // The safety notice is announced with the value it belongs to.
  const spoken = [...box.children].map(node => node.matches('.safety')
    ? [...node.children].map(line => line.textContent).join(' ') : node.textContent)
  return [name, ...spoken].filter(Boolean).map(text => text.replace(/\.$/, '')).join('. ')
}

function show(view) {
  state.view = view
  const [notice, source] = recordedNotes(view)
  $('panel').replaceChildren(...[notice, ...panel(view), source].flat().filter(Boolean))
  $('panel').dataset.state = view.kind
  $('panel').setAttribute('aria-busy', String(view.kind === 'loading'))
  $('panel-title').textContent = state.part
    ? state.part.name[0].toUpperCase() + state.part.name.slice(1) +
      (state.serial ? ` · serial ${state.serial}` : '')
    : 'Torque'
  $('status').textContent = view.kind === 'idle' ? '' : summary(view)
}

function press() {
  for (const button of document.querySelectorAll('[data-key]'))
    button.setAttribute('aria-pressed', String(button.dataset.key === state.part?.key))
  for (const button of document.querySelectorAll('[data-serial]'))
    button.setAttribute('aria-pressed', String(Number(button.dataset.serial) === state.serial))
  model?.highlight(state.part?.key)
  current()
}

// The collapsed list shows the number and the name of the chosen part.
function current() {
  $('current').textContent = state.part
    ? `${map.parts.indexOf(state.part) + 1} · ${label(state.part)}` : 'Select a part'
}

const narrow = matchMedia('(max-width: 700px)')
let focused = null

// Collapsed only on a narrow screen and when the machine can be drawn. Focus never
// stays on a control that has just been hidden.
function fold() {
  const picker = $('picker'), summary = picker.querySelector('summary')
  const active = document.activeElement === document.body ? focused : document.activeElement
  const inside = picker.contains(active)
  picker.open = !narrow.matches || $('stage').hidden
  if (!inside) return
  if (!picker.open) summary.focus({ preventScroll: true })
  else if (active === summary && !narrow.matches)
    $('parts').querySelector(`[data-key="${state.part?.key ?? map.parts[0].key}"]`).focus({ preventScroll: true })
}

function select(key) {
  state.part = map.parts.find(part => part.key === key)
  press()
  ask()
  // Explicit choice only. Opening the page keeps the whole machine in frame.
  model?.focus(key)
  if (narrow.matches && !$('stage').hidden) {
    const picker = $('picker')
    if (picker.contains(document.activeElement))
      picker.querySelector('summary').focus({ preventScroll: true })
    picker.open = false
  }
  if (narrow.matches)
    document.querySelector('.panel').scrollIntoView({ block: 'nearest' })
}

function render() {
  map.parts.forEach(part => {
    $('parts').querySelector(`[data-key="${part.key}"] span`).textContent = label(part)
  })
  current()
  show(state.view)
}

function hasWebGL() {
  return Boolean(document.createElement('canvas').getContext('webgl2'))
}

async function start() {
  map = await getJSON('parts-map.json')
  // Loaded up front, so the recorded answers survive a server that stops later.
  recording = getJSON('../data/recorded3d.json').catch(() => null)
  $('parts').replaceChildren(...map.parts.map((part, i) => h('li', {},
    h('button', { type: 'button', 'data-key': part.key, 'aria-pressed': 'false' },
      h('b', {}, String(i + 1)), h('span', {})))))
  $('serials').append(...map.serials.map(serial =>
    h('button', { type: 'button', 'data-serial': serial, 'aria-pressed': 'false' }, String(serial))))
  $('stage').replaceChildren(...map.parts.map((part, i) =>
    h('button', { type: 'button', tabindex: '-1', id: 'marker-' + part.key, 'data-key': part.key },
      String(i + 1))))
  for (const id of ['parts', 'stage']) $(id).addEventListener('click', event => {
    const key = event.target.closest('button')?.dataset.key
    if (key) select(key)
  })
  $('serials').addEventListener('click', event => {
    const serial = event.target.closest('button')?.dataset.serial
    if (!serial) return
    state.serial = Number(serial)
    press()
    ask()
  })
  render()
  document.addEventListener('focusin', event => { focused = event.target })
  narrow.addEventListener('change', fold)
  // The page opens on serial 4200 and the swing motor seal, answer included.
  state.serial = 4200
  state.part = map.parts.find(part => part.key === 'swing-motor-seal') ?? map.parts[0]
  press()
  ask()
  if (hasWebGL()) openModel()
  else fold()
}

// Loaded only when it can be drawn. If anything fails, the list is the whole page.
async function openModel() {
  const stage = $('stage')
  try {
    const { open } = await import('./view.js')
    stage.hidden = false
    fold()
    model = await open(stage, map.parts.map(part => part.key), select)
    model.highlight(state.part?.key)
  } catch (error) {
    console.warn('3D model unavailable', error)
    stage.hidden = true
    fold()
  }
}

start().catch(() => {
  $('panel').textContent = 'The page could not load.'
})
