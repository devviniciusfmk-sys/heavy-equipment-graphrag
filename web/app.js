// The page only shows what the API returns. Text is inserted as text, never as markup.
import { $, getJSON, h, measured, onLanguage, page, t, translate } from './base.js'

const state = { version: null, mode: 'answer', asked: '', view: null, notice: '' }
let catalog, recorded, sequence = 0

const versions = () => catalog.machines.flatMap(machine =>
  machine.versions.map(version => ({ ...version, model: machine.model })))
const versionById = id => versions().find(version => version.id === id)
const fits = (question, version) => question.models.includes(version.model)
const offered = version => catalog.questions.filter(question => fits(question, version))
const versionLabel = version => `${version.model} · ${t('serial', 'série')} ${version.serial}`
const presetFor = text => catalog.questions.find(q => q.en === text.trim() || q.pt === text.trim())

const REFUSALS = {
  missing_model: ['Missing model', 'Falta o modelo'],
  missing_serial: ['Missing serial number', 'Falta o número de série'],
  unknown_machine: ['Unknown machine', 'Máquina desconhecida'],
  no_evidence: ['No evidence in the sources', 'Sem evidência nas fontes'],
  out_of_scope: ['Out of scope', 'Fora do escopo'],
  conflicting_sources: ['Conflicting sources', 'Fontes em conflito'],
  unsafe_request: ['Unsafe request', 'Pedido inseguro'],
  failed_verification: ['Failed verification', 'Reprovada na conferência']
}
const RELATIONS = {
  INDICATES: ['indicates', 'indica'], FIXED_BY: ['fixed by', 'resolve com'],
  HAS_SPEC: ['has spec', 'especifica'], REQUIRES_TOOL: ['requires tool', 'usa ferramenta'],
  REQUIRES_SAFETY: ['requires safety', 'exige segurança'], USES_PART: ['uses part', 'usa peça'],
  LOCATED_IN: ['located in', 'fica em']
}
const CONFIDENCE = { high: ['High', 'Alta'], medium: ['Medium', 'Média'], low: ['Low', 'Baixa'] }

// Translations of the safety notices the engine writes. The original stays on screen.
const SAFETY_PT = { 'Safety: hydraulic lockout.': 'Segurança: bloqueio hidráulico.' }

// What the question asks for decides the headline, the marked sentence and the end of the path.
const focusOf = question => /\b(tool|ferramenta)\b/i.test(question) ? 'tool'
  : /\b(part|peça)\b/i.test(question) ? 'part' : 'spec'
const LINE = { tool: /^Tools?:/, part: /^Parts?:/, spec: /\d (N·m|kPa)\b/ }
const headline = item => item.response.text.split('\n').find(line => LINE[focusOf(item.question)].test(line))
// "Part: PX-7731-C." -> "PX-7731-C"
const named = line => line?.replace(/^[^:]*:\s*/, '').replace(/\.$/, '')

// The sentence of a cited section that names the part or tool, if the source has one.
function namingSentence(item) {
  const name = named(headline(item))
  if (!name) return null
  for (const citation of item.response.citations) {
    const sentence = item.sections[citation.section_id]?.body.split(/(?<=\.)\s+/)
      .find(text => text.toLowerCase().includes(name.toLowerCase()))
    if (sentence) return { section_id: citation.section_id, quote: sentence }
  }
  return null
}

// What gets marked: the engine's quotes for a value, the naming sentence for a part or tool.
function proof(item) {
  if (focusOf(item.question) === 'spec' || item.response.status === 'refused') return item.response.citations
  const found = namingSentence(item)
  return found ? [found] : []
}

async function askOne(question, version) {
  if (question.trim().length < 3) return { kind: 'invalid', version, question }
  // Only a preset can be sent, and only by its ID.
  const preset = presetFor(question)
  if (!preset) return { kind: 'closed', version, question }
  const request = { question_id: preset.id, machine: { model: version.model, serial: version.serial } }
  try {
    const response = await getJSON('v1/ask', {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(request)
    })
    const ids = [...new Set(response.citations.map(c => c.section_id))]
    const sections = await Promise.all(ids.map(id =>
      getJSON('v1/sections/' + encodeURIComponent(id)).catch(() => null)))
    return { kind: 'live', version, question, response,
      sections: Object.fromEntries(ids.map((id, i) => [id, sections[i]])) }
  } catch (error) {
    if (error.status === 422) return { kind: 'invalid', version, question }
    if (error.status === 403) return { kind: 'closed', version, question }
    const saved = Object.values(recorded?.answers ?? {}).find(entry =>
      entry.request.question_id === preset.id && entry.request.machine.model === version.model &&
      entry.request.machine.serial === version.serial)
    const busy = error.status === 429
    if (!saved) return { kind: 'offline', busy, version, question }
    return { kind: 'recorded', busy, version, question, response: saved.response, sections: recorded.sections }
  }
}

async function run(mode = state.mode) {
  const current = ++sequence
  state.mode = mode
  const notice = state.notice
  state.notice = ''
  // What is asked is always the text on the screen. A preset is sent in English.
  const typed = $('question').value
  state.asked = presetFor(typed)?.en ?? typed
  const chosen = versionById(state.version)
  const targets = mode === 'compare' ? versions().filter(v => v.model === chosen.model) : [chosen]
  state.view = null
  render()
  const view = await Promise.all(targets.map(version => askOne(state.asked, version)))
  if (current !== sequence) return
  state.view = view
  render()
  $('status').textContent = notice || t('Result updated', 'Resultado atualizado')
}

function marked(body, quotes) {
  // Ranges of every quote inside the section, merged and wrapped in <mark>.
  const ranges = quotes.map(q => [body.indexOf(q), body.indexOf(q) + q.length])
    .filter(([start]) => start >= 0).sort((a, b) => a[0] - b[0])
  const parts = []
  let at = 0
  for (const [start, end] of ranges) {
    if (end <= at) continue
    parts.push(body.slice(at, Math.max(at, start)), h('mark', {}, body.slice(Math.max(at, start), end)))
    at = end
  }
  parts.push(body.slice(at))
  return parts
}

function sources(item) {
  const marks = proof(item)
  const bySection = Map.groupBy(item.response.citations, c => c.section_id)
  if (!bySection.size) return null
  // The section that states the value comes first. One that does not is the procedure.
  const values = item.response.text.match(/\d+ (N·m|kPa)/g) ?? []
  const statesValue = citations => values.some(value => citations.some(c => c.quote.includes(value)))
  const ordered = [...bySection].sort((a, b) => Number(statesValue(b[1])) - Number(statesValue(a[1])))
  return h('section', { class: 'source' },
    h('h3', {}, t('Source', 'Fonte')),
    ordered.map(([id, citations]) => {
      const section = item.sections[id]
      const quotes = marks.filter(c => c.section_id === id).map(c => c.quote)
      const procedure = values.length > 0 && !statesValue(citations)
      const heading = procedure ? t('Repair procedure', 'Procedimento') : section?.heading
      // Without the section text, the engine's own quotes are all there is to show.
      const missing = section ? quotes.filter(q => !section.body.includes(q)) : citations.map(c => c.quote)
      return h('div', { class: 'cite', lang: 'en' },
        section && h('p', { class: 'heading', lang: procedure ? page.lang : null }, heading),
        section && h('p', { class: 'doc' },
          `${section.document_title} · rev. ${section.revision} · ${section.effective}`),
        h('blockquote', {},
          section && marked(section.body, quotes),
          missing.map(q => h('p', {}, h('mark', {}, q)))))
    }))
}

// The manual's own name for a node; its ID never reaches the screen.
const nameOf = (names, id) => names?.[id] ?? id.split(':').slice(1).join(':').replaceAll('-', ' ')

// A part also carries its number, which the answer and the order form use.
const titled = (names, id) => id.startsWith('part:')
  ? `${nameOf(names, id)} · ${id.slice(5).toUpperCase()}` : nameOf(names, id)

function nodeBox(names, id, last) {
  return h('span', { class: last ? 'node end' : 'node' },
    h('small', {}, id.split(':')[0]), titled(names, id))
}

function mainPath(response, focus) {
  const cited = new Set(response.citations.map(c => c.section_id))
  const score = path => {
    const last = path.steps.at(-1)
    return (last.dst.startsWith(focus + ':') && cited.has(last.section_id) ? 100 : 0) +
      (path.steps.every(step => cited.has(step.section_id)) ? 10 : 0) + path.steps.length
  }
  return [...response.paths].sort((a, b) => score(b) - score(a))[0]
}

const relation = rel => t(...(RELATIONS[rel] ?? [rel, rel]))

function graph(response, focus) {
  const path = mainPath(response, focus)
  if (!path) {
    return h('section', { class: 'path' }, h('h3', {}, t('Graph path', 'Caminho no grafo')),
      h('p', {}, t('No graph path for this answer.', 'Esta resposta não tem caminho no grafo.')))
  }
  const steps = path.steps
  const all = [...new Set(response.paths.flatMap(p => p.steps)
    .map(s => `${nameOf(response.names, s.src)} → ${relation(s.rel)} → ${nameOf(response.names, s.dst)}`))]
  return h('section', { class: 'path' },
    h('h3', {}, t('Graph path', 'Caminho no grafo')),
    h('ol', { lang: 'en' },
      h('li', {}, nodeBox(response.names, steps[0].src, false)),
      steps.map((step, i) => h('li', {},
        h('span', { class: 'edge', lang: page.lang }, relation(step.rel)),
        nodeBox(response.names, step.dst, i === steps.length - 1)))),
    h('details', { class: 'relations' },
      h('summary', {}, t(`All ${all.length} relations`, `Todas as ${all.length} relações`)),
      h('ul', {}, all.map(line => h('li', {}, line)))))
}

const outage = item => item.busy
  ? t('Too many requests. Wait a moment and try again.', 'Muitos pedidos. Espere um pouco e tente de novo.')
  : t('API unavailable.', 'API fora do ar.')

// The engine's notice in its own words, with the translation under it.
const safety = notices => notices.length > 0 && h('div', { class: 'safety' },
  h('strong', { class: 'signal', lang: 'en' }, 'WARNING'), [...new Set(notices)].flatMap(s => [
  h('p', { lang: 'en' }, s),
  page.lang === 'pt' && SAFETY_PT[s] && h('p', { class: 'translation' }, `Tradução: ${SAFETY_PT[s]}`)
]))

// Both versions' values together, above the details.
function summary(items) {
  if (!items.every(item => item.response && item.response.status !== 'refused' && headline(item))) return null
  const values = items.map(item => focusOf(item.question) === 'spec'
    ? headline(item).match(/\d+ (N·m|kPa)/)?.[0] : named(headline(item)))
  if (values.length < 2 || !values.every(Boolean)) return null
  const same = new Set(values).size === 1
  return h('div', { class: 'summary' },
    h('h3', {}, same ? t('Same in both versions', 'Igual nas duas versões')
      : t('Different between versions', 'Muda entre as versões'),
    items.some(item => item.kind === 'recorded') && h('span', { class: 'tag' }, t('Recorded', 'Gravado'))),
    safety(items.flatMap(item => item.response.safety)),
    h('dl', {}, items.map((item, i) => h('div', {},
      h('dt', {}, versionLabel(item.version)), h('dd', { lang: 'en' }, measured(values[i]))))))
}

function body(item, paired) {
  const heading = paired ? versionLabel(item.version) : t('Answer', 'Resposta')
  if (item.kind === 'invalid') {
    return h('div', { class: 'facts' }, h('h2', {}, heading),
      h('p', {}, t('The question must have 3 to 500 characters.', 'A pergunta precisa ter de 3 a 500 letras.')))
  }
  if (item.kind === 'closed') {
    return h('div', { class: 'facts' }, h('h2', {}, heading),
      h('p', { class: 'answer' }, t('Only the preset questions are answered. Free-text questions are still being tested.', 'Só as perguntas prontas são respondidas. A pergunta livre está em teste.')),
      h('p', {}, t('Pick one of them.', 'Escolha uma delas.')))
  }
  if (item.kind === 'offline') {
    return h('div', { class: 'facts' }, h('h2', {}, heading),
      h('p', { class: 'alert' }, outage(item)),
      h('p', {}, t('There is no recorded example for this question. Select a preset question or try again later.',
        'Não há exemplo gravado para esta pergunta. Escolha uma pergunta pronta ou tente mais tarde.')))
  }
  const r = item.response
  const lines = r.text.split('\n').filter(Boolean)
  const value = headline(item)
  const refused = r.status === 'refused'
  return h('article', {},
    h('div', { class: 'facts' },
      item.kind === 'recorded' && h('p', { class: 'alert' },
        `${outage(item)} ${t('Recorded example', 'Exemplo gravado')}`),
      h('div', { class: 'row' }, h('h2', {}, heading),
        h('span', { class: item.kind === 'live' ? 'tag real mode' : 'tag mode' },
          item.kind === 'live' ? t('Live', 'Ao vivo') : t('Recorded', 'Gravado')),
        h('span', { class: 'tag origin' }, t('Synthetic', 'Sintético'))),
      safety(r.safety),
      refused
        ? [h('p', { class: 'answer' }, t(...(REFUSALS[r.refusal] ?? ['Refused', 'Recusado']))),
          lines.map(line => h('p', { lang: 'en' }, line))]
        : value && h('p', { class: 'answer', lang: 'en' }, measured(value)),
      !refused && excerpt(item, value)),
    graph(r, focusOf(item.question)),
    h('div', { class: 'facts rest' },
      item.kind === 'recorded' && h('p', { class: 'recording' },
        // A preset is recorded in English, whatever the page language.
        '“', h('span', { lang: presetFor(item.question) ? 'en' : null }, item.question),
        `” · ${versionLabel(item.version)} · commit ${recorded.commit.slice(0, 7)}`),
      !refused && h('div', { class: value ? 'lines' : 'lines only', lang: 'en' },
        lines.filter(line => line !== value).map(line => h('p', {}, measured(line)))),
      r.confidence && h('details', { class: 'confidence' },
        h('summary', {}, t('Confidence: ', 'Confiança: ') + t(...CONFIDENCE[r.confidence])),
        h('ul', { lang: 'en' }, r.confidence_reasons.map(reason => h('li', {}, reason)))),
      sources(item)))
}

function renderResult() {
  const result = $('result')
  if (state.view === null) {
    result.replaceChildren(h('p', { class: 'facts' }, t('Searching…', 'Buscando…')))
  } else if (state.mode === 'compare') {
    result.replaceChildren(
      h('h2', { class: 'pairtitle', lang: presetFor(state.asked) ? page.lang : null },
        presetFor(state.asked)?.[page.lang] ?? state.asked),
      // replaceChildren would print "null", so an absent summary is left out of the list.
      ...[summary(state.view)].filter(Boolean),
      h('div', { class: 'pair' }, state.view.map(item => body(item, true))))
  } else {
    result.replaceChildren(body(state.view[0], false))
  }
  result.dataset.mode = state.mode
  result.setAttribute('aria-busy', String(state.view === null))
  result.setAttribute('aria-label', t('Result', 'Resultado'))
}

// The language only travels in the URL, so links to the other pages have to carry it.
function links() {
  for (const link of document.querySelectorAll('a[data-page]')) {
    const [path, hash] = link.dataset.page.split('#')
    link.setAttribute('href', path + (page.lang === 'pt' ? '?lang=pt' : '') + (hash ? '#' + hash : ''))
  }
}

// The marked sentence sits next to the answer; the whole section stays further down.
function excerpt(item, value) {
  // With the unit, so that a model name such as PX-210 is not read as the value 210.
  const values = value?.match(/\d+ (N·m|kPa)/g) ?? []
  const marks = proof(item)
  const citation = marks.find(c => values.some(v => c.quote.includes(v))) ?? marks[0]
  if (!citation) {
    // Only a section whose text arrived can be said not to name the part or tool.
    const cited = item.response.citations
    const read = cited.length > 0 && cited.every(c => item.sections[c.section_id])
    return focusOf(item.question) === 'spec' || !read ? null : h('p', { class: 'excerpt' }, t(
      'The cited text does not name it; this link comes from the graph.',
      'O texto citado não traz esse nome; a ligação vem do grafo.'))
  }
  const heading = item.sections[citation.section_id]?.heading
  return h('p', { class: 'excerpt', lang: 'en' }, heading && h('span', {}, heading), ' ',
    h('mark', {}, citation.quote.replace(/(\d) (?=N·m|kPa)/g, '$1\u00a0')))
}

function render() {
  translate()
  document.title = t('Workshop manual', 'Manual de oficina') + ' · Heavy Equipment GraphRAG'
  $('machine').replaceChildren(...versions().map(version =>
    h('option', { value: version.id }, versionLabel(version))))
  $('machine').value = state.version
  const preset = presetFor(state.asked)
  const choices = offered(versionById(state.version))
  $('preset-count').textContent = String(choices.length).padStart(2, '0')
  $('choices').replaceChildren(...catalog.questions.flatMap((question, i) => {
    if (!choices.includes(question)) return []
    return h('button', { type: 'button', 'data-question': question.id, 'aria-controls': 'result',
      'aria-pressed': String(question === preset) },
    h('span', {}, `0${i + 1}`), question[page.lang])
  }))
  $('compare').setAttribute('aria-pressed', String(state.mode === 'compare'))
  renderResult()
  staleness()
  links()
}

// Says so when the text on screen is no longer the question that was answered.
function staleness() {
  const typed = $('question').value
  // An English preset left in the box of a Portuguese page is read with English pronunciation.
  if (presetFor(typed)?.en === typed.trim()) $('question').lang = 'en'
  else $('question').removeAttribute('lang')
  // A question too short to be sent was never answered, so there is nothing to point back to.
  const changed = state.asked.trim().length >= 3 &&
    (presetFor(typed)?.en ?? typed) !== state.asked
  const asked = presetFor(state.asked)?.[page.lang] ?? state.asked
  const notice = changed ? t(`The question changed. Press Ask. The result below answers: “${asked}”`,
    `A pergunta mudou. Aperte Perguntar. O resultado abaixo responde: “${asked}”`) : ''
  $('stale').hidden = !changed
  // Rewriting the same text would make a screen reader repeat it on every letter.
  if ($('stale').textContent !== notice) $('stale').textContent = notice
}

function reveal() {
  const output = $('result').parentElement
  $('result').focus({ preventScroll: true })
  const box = output.getBoundingClientRect()
  if (box.top < 0 || box.top > innerHeight / 2) output.scrollIntoView({ block: 'start' })
}

function submit() {
  run(state.mode === 'compare' ? 'compare' : 'answer')
  reveal()
}

function listen() {
  $('query').addEventListener('submit', event => { event.preventDefault(); submit() })
  $('question').addEventListener('input', staleness)
  $('question').addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); submit() }
  })
  $('machine').addEventListener('change', event => {
    state.version = event.target.value
    const version = versionById(state.version)
    const current = presetFor($('question').value)
    if (!current || !fits(current, version)) {
      const next = offered(version)[0]
      $('question').value = next[page.lang]
      state.notice = t(
        `This machine uses another question: “${next.en}”`,
        `Esta máquina usa outra pergunta: “${next.pt}”`)
    }
    run(state.mode === 'compare' ? 'compare' : 'answer')
  })
  $('compare').addEventListener('click', () => {
    run(state.mode === 'compare' ? 'answer' : 'compare')
    reveal()
  })
  $('choices').addEventListener('click', event => {
    const id = event.target.closest('button')?.dataset.question
    if (!id) return
    const question = catalog.questions.find(q => q.id === id)
    // The catalog serial is only a fallback. A selected machine that accepts
    // this question stays, so PD-90 8210 does not jump back to 7999 or PL-150.
    const current = versionById(state.version)
    if (!current || !fits(question, current)) state.version = question.version
    $('question').value = question[page.lang]
    run(state.mode === 'compare' ? 'compare' : 'answer')
    if (!wide.matches) $('presets').open = false
    reveal()
  })
  onLanguage(() => {
    const preset = presetFor($('question').value)
    if (preset) $('question').value = preset[page.lang]
    render()
  })
  wide.addEventListener('change', () => { $('presets').open = wide.matches })
}

const wide = matchMedia('(min-width: 841px)')

async function start() {
  // Loaded up front, so the recorded examples survive an API that stops later.
  ;[catalog, recorded] = await Promise.all([
    getJSON('data/catalog.json'),
    getJSON('data/recorded.json').catch(() => null)
  ])
  const first = catalog.questions[0]
  state.version = first.version
  $('question').value = first[page.lang]
  $('presets').open = wide.matches
  listen()
  await run('answer')
}

start().catch(() => {
  $('result').textContent = t('The demo could not load.', 'A demonstração não carregou.')
})
