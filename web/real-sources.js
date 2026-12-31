// Real sources screens. The client owns the wire. A path is drawn only from view.path.
import { $, h, onLanguage, page, t, translate } from './base.js'
import { createClient, validateQuestion } from './real-api.js'

const COPY = {
  no_safe_reference: ['No approved source answers this', 'Nenhuma fonte aprovada responde isso',
    'Try a specific component and symptom, a rule or a dated MSHA case.',
    'Informe um componente e um sintoma, uma norma ou a data de um caso da MSHA.'],
  torque_without_value: ['No torque value in the M9 cards', 'Sem valor de torque nas fichas do M9',
    'The reviewed cards provide no torque value. See the related page below.',
    'As fichas revisadas não informam o torque. O link para a página relacionada está abaixo.'],
  torque_without_page: ['No torque value or matching page', 'Sem torque ou página correspondente',
    'The cards do not specify a torque value. Name the component to narrow the search.',
    'As fichas não informam o torque. Indique o componente para refinar a busca.'],
  ambiguous_source: ['Pick one source', 'Escolha uma fonte',
    'This question mixes sources or matches more than one approved subject. Ask about one card, 30 CFR 56.14105, or one MSHA case.',
    'Esta pergunta mistura fontes ou combina com mais de um assunto aprovado. Pergunte sobre uma ficha, a 30 CFR 56.14105 ou um caso da MSHA.'],
  out_of_scope: ['This page does not cover that', 'Esta página não cobre isso',
    'This route answers only the approved M9 cards, 30 CFR 56.14105, and the seven MSHA cases.',
    'Esta rota responde só às fichas aprovadas do M9, à 30 CFR 56.14105 e aos sete casos da MSHA.'],
  short_limit: ['Too many requests', 'Muitos pedidos seguidos',
    'Wait one minute and try again. Your question is still in the box.',
    'Espere um minuto e tente de novo. Sua pergunta continua na caixa.'],
  daily_visitor_limit: ['Daily question limit reached', 'Limite diário de perguntas atingido',
    'You reached today’s limit of questions on this page. The counter resets at midnight, Brasília time (BRT). The preset questions on the fictional machine keep working.',
    'Você chegou ao limite de perguntas de hoje nesta página. O contador zera à meia-noite, horário de Brasília (BRT). As perguntas prontas da máquina fictícia continuam funcionando.'],
  daily_total_limit: ['The demo is full for today', 'A demo lotou por hoje',
    'The demo reached its total number of questions for today, across all visitors. It opens again at midnight, Brasília time (BRT). It is not your fault. The preset questions on the fictional machine keep working.',
    'A demo chegou ao total de perguntas de hoje, somando todos os visitantes. Ela volta à meia-noite, horário de Brasília (BRT). Não é culpa sua. As perguntas prontas da máquina fictícia continuam funcionando.'],
  busy: ['The service is busy', 'O serviço está ocupado',
    'Too many people are asking at once. Wait a few seconds and try again. Your question is still in the box and was not saved anywhere.',
    'Muita gente perguntando ao mesmo tempo. Espere alguns segundos e tente de novo. Sua pergunta continua na caixa e não foi guardada em lugar nenhum.'],
  deadline_exceeded: ['The service ran out of time', 'O serviço esgotou o tempo',
    'The request took too long. Try again. Your question is still in the box and was not saved anywhere.',
    'O pedido demorou demais. Tente de novo. Sua pergunta continua na caixa e não foi guardada em lugar nenhum.'],
  source_unavailable: ['The source is unavailable', 'A fonte está indisponível',
    'The source could not be read. Try again later. Your question is still in the box and was not saved anywhere.',
    'Não foi possível ler a fonte. Tente de novo mais tarde. Sua pergunta continua na caixa e não foi guardada em lugar nenhum.'],
  internal_error: ['The service had an error', 'O serviço teve um erro',
    'The request failed. Try again. Your question is still in the box and was not saved anywhere.',
    'O pedido falhou. Tente de novo. Sua pergunta continua na caixa e não foi guardada em lugar nenhum.'],
  invalid_response: ['The response could not be shown', 'A resposta não pôde ser mostrada',
    'The response was not in the expected shape, so nothing from it is shown. Try again.',
    'A resposta não veio no formato esperado, então nada dela aparece. Tente de novo.'],
  network_error: ['No connection', 'Sem conexão',
    'The request could not be completed. Check your internet connection and try again. Your question is still in the box.',
    'Não foi possível concluir o envio. Confira sua conexão com a internet e tente de novo. Sua pergunta continua na caixa.'],
  question_too_long: ['The question is too long', 'A pergunta é longa demais',
    'Nothing was sent. Shorten the question to 300 characters or less and ask again.',
    'Nada foi enviado. Encurte a pergunta para 300 caracteres ou menos e pergunte de novo.'],
  empty_question: ['Enter a question', 'Digite uma pergunta',
    'Describe a component and a symptom.', 'Descreva um componente e um sintoma.'],
  invalid_type: ['Check your question', 'Confira a pergunta',
    'Use one line without control characters.', 'Use uma linha sem caracteres de controle.'],
  unsafe_request: ['I can’t guide this hazardous work', 'Não posso orientar essa intervenção perigosa',
    'See the general rule and the separate incident report below.',
    'Consulte a norma geral e o relatório do caso abaixo.'],
  send_failed: ['The question could not be sent', 'Não foi possível enviar',
    'Change the question and ask again. Nothing was stored in this browser.',
    'Mude a pergunta e envie de novo. Nada foi guardado neste navegador.']
}

const EXTERNAL = 'M14 4h6v6M20 4l-9 9M18 14v6H4V6h6'
const SEARCH = 'M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13Zm5 11.5L21 21'
const WARN = 'M12 3 2.5 20h19L12 3Zm0 6v5m0 3v.5'
const BLOCK = 'M8 3h8l5 5v8l-5 5H8l-5-5V8l5-5Zm-1 9h10'

let asked = ''
let pendingFocus = false
let suppress = false

function icon(path) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('class', 'icon')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('aria-hidden', 'true')
  svg.setAttribute('focusable', 'false')
  svg.setAttribute('fill', 'none')
  svg.setAttribute('stroke', 'currentColor')
  svg.setAttribute('stroke-width', '2')
  svg.setAttribute('stroke-linecap', 'square')
  const shape = document.createElementNS('http://www.w3.org/2000/svg', 'path')
  shape.setAttribute('d', path)
  svg.append(shape)
  return svg
}

function pageHref(file) {
  const [path, hash] = file.split('#')
  return path + (page.lang === 'pt' ? '?lang=pt' : '') + (hash ? '#' + hash : '')
}

function bindLinks() {
  for (const link of document.querySelectorAll('a[data-page]'))
    link.setAttribute('href', pageHref(link.dataset.page))
}

function httpsUrl(value) {
  if (typeof value !== 'string' || !/^https:\/\//i.test(value)) return null
  try {
    const url = new URL(value)
    if (url.protocol === 'https:' && !url.username && !url.password) return url
  } catch { /* Leave the link out. */ }
  return null
}

function httpsHref(value) {
  return httpsUrl(value)?.href || ''
}

function ecfrHost(value) {
  const host = httpsUrl(value)?.hostname.toLowerCase() || ''
  return host === 'ecfr.gov' || host.endsWith('.ecfr.gov')
}

function line(text) {
  return typeof text === 'string' && text.trim() && !/[\p{Cc}\p{Cs}]/u.test(text) ? text : ''
}

function summary(text) {
  if (typeof text !== 'string') return ''
  const kept = text.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
  if (!kept.trim()) return ''
  for (const ch of kept) {
    if (ch === '\n' || ch === '\t') continue
    if (/[\p{Cc}\p{Cs}]/u.test(ch)) return ''
  }
  return kept
}

function pair(key) {
  const row = COPY[key] || COPY.send_failed
  return { title: t(row[0], row[1]), body: t(row[2], row[3]) }
}

function external(href, label, className) {
  const safe = httpsHref(href)
  if (!safe) return null
  return h('a', { class: className, href: safe, target: '_blank', rel: 'noopener noreferrer' },
    label, icon(EXTERNAL), h('span', { class: 'sr' }, t('(opens in a new tab)', '(abre em nova aba)')))
}

function editButton(label) {
  return h('button', { class: 'btn', type: 'button' }, label)
}

function presetLink() {
  return h('a', { class: 'btn ghost', href: pageHref('index.html#presets') }, t('Use the preset questions', 'Usar as perguntas prontas'))
}

function againButton() {
  return h('button', { class: 'btn', type: 'button', 'data-again': 'true' }, t('Try again', 'Tentar de novo'))
}

function focusQuestion() {
  $('source-question').focus()
}

function submitLabel(busy) {
  const label = $('source-submit-label')
  label.textContent = busy
    ? t('Searching…', 'Buscando…')
    : t('Ask the real sources', 'Perguntar às fontes reais')
}

function sourceLine() {
  return t('Real sources · M9 cards, 30 CFR 56.14105, MSHA', 'Fontes reais · fichas do M9, 30 CFR 56.14105, MSHA')
}

function markSeals() {
  for (const tag of document.querySelectorAll('.scope .tag.real'))
    tag.dataset.seal = 'real'
}

function strip() {
  return h('div', { class: 'strip' },
    h('div', { class: 'src' },
      h('span', { class: 'tag real', 'data-seal': 'real' }, 'Real'),
      h('span', {}, sourceLine())))
}

function badge(kind, path) {
  return h('div', { class: 'badge ' + kind, 'aria-hidden': 'true' }, icon(path))
}

function panel(badgeKind, path, title, why, body, extra, actions) {
  return h('div', { class: badgeKind === 'neutral' ? 'state neutral' : 'state' },
    badge(badgeKind, path),
    h('div', { class: 'stbody' },
      h('h2', { class: 'stitle' }, title),
      why ? h('p', { class: 'why' }, why) : null,
      body ? h('p', { class: 'api' }, body) : null,
      extra || null,
      actions?.length ? h('div', { class: 'acts' }, actions) : null))
}

function meta(item) {
  const bits = []
  const printed = line(item.page)
  if (printed) bits.push(h('span', {}, t('Printed page ', 'Página impressa ') + printed))
  if (Number.isSafeInteger(item.pdf_page) && item.pdf_page > 0)
    bits.push(h('span', {}, t('PDF page ', 'Página do PDF ') + item.pdf_page))
  const date = line(item.date)
  if (/^\d{4}-\d\d-\d\d$/.test(date)) bits.push(h('span', {}, date))
  return bits.length ? h('p', { class: 'itemmeta' }, bits) : null
}

function itemArticle(item, lead) {
  const title = line(item.title) || line(item.citation) || line(item.cited_rule)
  const text = summary(item.text)
  const repeated = text && (text === lead || lead.startsWith(text.replace(/\.$/, '') + ' (p'))
  const kind = item.kind === 'standard'
    ? t('Rule', 'Norma')
    : item.kind === 'case' ? t('MSHA case', 'Caso da MSHA') : t('M9 card', 'Ficha do M9')
  const detail = line(item.section_id)
  const standardLabel = ecfrHost(item.link)
    ? t('Open the rule (eCFR)', 'Abrir a norma (eCFR)')
    : t('Open the original', 'Abrir o original')
  const links = h('div', { class: 'links' },
    external(item.link, item.kind === 'case'
      ? t('Open the final report', 'Abrir o relatório')
      : item.kind === 'standard' ? standardLabel
      : t('Open the original page', 'Abrir a página original'), 'orig'),
    external(item.scope_link, t('Open the scope', 'Abrir a abrangência'), 'orig'))
  return h('article', { class: 'item' },
    h('p', { class: 'kind' }, h('span', {}, kind), detail ? h('span', { class: 'tag rule' }, detail) : null),
    title ? h('p', { class: 'itemtitle' }, title) : null,
    !repeated && text ? h('p', { class: 'itemtext' }, text) : null,
    meta(item),
    links)
}

function localQuestion() {
  if (!asked) return null
  return h('p', { class: 'localq' },
    h('b', {}, t('Question sent', 'Pergunta enviada')),
    asked)
}

function step(kind, label, title, detail) {
  return h('li', { 'data-step': kind },
    h('span', { class: 'sl' }, label),
    h('span', { class: 'st' }, title, detail ? h('small', {}, detail) : null))
}

function pathPage(value) {
  if (typeof value === 'number' && Number.isSafeInteger(value) && value > 0) return String(value)
  return line(value)
}

function graphStep(edge) {
  if (!edge || typeof edge !== 'object') return null
  const source = line(edge.source)
  const relation = line(edge.relation)
  const target = line(edge.target)
  const section = line(edge.section)
  if (!source || !relation || !target || !section) return null
  return h('li', { 'data-step': 'graph' },
    h('span', { class: 'sl' }, t('Link', 'Ligação')),
    h('span', { class: 'st' }, source, '\n', relation, '\n', target, '\n', section))
}

function pathTrail(path) {
  if (!path || typeof path !== 'object' || Array.isArray(path)) return null
  const steps = []
  const machine = path.machine
  if (machine && typeof machine === 'object') {
    const model = line(machine.model)
    const serial = Number.isInteger(machine.serial) && machine.serial > 0 ? String(machine.serial) : ''
    if (model || serial) steps.push(step('machine', t('Machine', 'Máquina'), [model, serial].filter(Boolean).join(' · ')))
  }
  for (const row of Array.isArray(path.sections) ? path.sections : []) {
    if (!row || typeof row !== 'object') continue
    const id = line(row.id)
    const title = line(row.title)
    if (id || title) steps.push(step('sections', t('Section', 'Seção'), [id, title].filter(Boolean).join(' · ')))
  }
  for (const edge of Array.isArray(path.edges) ? path.edges : []) {
    const row = graphStep(edge)
    if (row) steps.push(row)
  }
  for (const src of Array.isArray(path.sources) ? path.sources : []) {
    if (!src || typeof src !== 'object') continue
    const page = pathPage(src.page)
    const href = httpsHref(src.link)
    if (!page && !href) continue
    const row = step('source', t('Source', 'Fonte'), page ? t('Page ', 'Página ') + page : t('Source', 'Fonte'))
    if (href) row.querySelector('.st').append(external(href, t('Open the page', 'Abrir a página'), 'orig'))
    steps.push(row)
  }
  if (!steps.length) return null
  const count = steps.length === 1 ? t('1 step', '1 passo') : t(steps.length + ' steps', steps.length + ' passos')
  return h('aside', { class: 'trail' },
    h('h3', {}, t('Path of the answer', 'Caminho da resposta') + ' · ' + count),
    h('ol', { class: 'tsteps' }, steps),
    h('p', { class: 'note' }, t('Only a step the API returned is shown.', 'Só aparece o passo que a API devolveu.')))
}

function related(item) {
  const title = line(item.title) || line(item.citation)
  return h('div', { class: 'relpage' },
    h('p', { class: 'kind' }, t('Related page · not a torque value', 'Página relacionada · não é valor de torque')),
    title ? h('p', { class: 'itemtitle' }, title) : null,
    meta(item),
    external(item.link, t('Open the original page', 'Abrir a página original'), 'orig'))
}

function idleView() {
  return h('div', { class: 'empty' },
    h('h2', {}, t('How to read an answer', 'Como ler uma resposta')),
    h('ul', { class: 'tiles' },
      h('li', {}, h('strong', {}, t('The source, every time', 'A fonte, sempre')),
        h('span', {}, t('Each answer has a link to the original page, rule or report.',
          'Cada resposta tem o link da página, da norma ou do relatório original.'))),
      h('li', {}, h('strong', {}, t('The path it followed', 'O caminho que seguiu')),
        h('span', {}, t('You see the steps that arrived. A step that did not arrive is not drawn.',
          'Você vê os passos que chegaram. Passo que não chegou não é desenhado.'))),
      h('li', {}, h('strong', {}, t('No made-up values', 'Sem valor inventado')),
        h('span', {}, t('If the sources do not say it, the page says so. It never guesses a number.',
          'Se as fontes não dizem, a página diz isso. Ela nunca chuta um número.')))),
    h('p', {}, t('Your answer appears here.', 'Sua resposta aparece aqui.')))
}

function loadingView() {
  return h('div', { class: 'resgrid' },
    h('section', { class: 'items' },
      h('div', { class: 'working' },
        h('span', { class: 'bars', 'aria-hidden': 'true' }, h('i'), h('i'), h('i')),
        h('span', {}, t('Searching the approved sources…', 'Buscando nas fontes aprovadas…'))),
      h('p', {}, t('This can take a few seconds. Your question stays in the box.',
        'Pode levar alguns segundos. Sua pergunta continua na caixa.'))))
}

function answerItems(items, lead = '') {
  const articles = items.map(item => itemArticle(item, lead))
  if (articles.length <= 3) return articles
  const extra = h('div', { id: 'source-items', hidden: '' }, articles.slice(3))
  const label = t('Show all', 'Ver tudo') + ' (' + articles.length + ')'
  const toggle = h('button', {
    type: 'button',
    class: 'showall',
    'data-show-all': 'true',
    'aria-expanded': 'false',
    'aria-controls': extra.id
  }, label)
  toggle.addEventListener('click', () => {
    extra.hidden = !extra.hidden
    toggle.setAttribute('aria-expanded', String(!extra.hidden))
    toggle.textContent = extra.hidden ? label : t('Show less', 'Mostrar menos')
    toggle.focus()
  })
  return [...articles.slice(0, 3), toggle, extra]
}

function answerView(view) {
  const items = (Array.isArray(view.items) ? view.items : []).filter(item => item && typeof item === 'object')
  const lead = summary(view.text)
  return h('div', { class: 'resgrid' },
    h('section', { class: 'items' },
      h('h2', {}, t('Answer', 'Resposta')),
      localQuestion(),
      lead ? h('p', { class: 'lead' }, lead) : null,
      answerItems(items, lead)))
}

function render(view) {
  if (suppress) return
  const box = $('source-result')
  const state = typeof view?.state === 'string' ? view.state : 'error'
  const reason = typeof view?.reason === 'string' ? view.reason : ''
  box.dataset.state = state
  box.dataset.resultRoute = 'real'
  if (reason) box.dataset.reason = reason
  else delete box.dataset.reason
  const alerting = state === 'refused' || state === 'error' || state === 'limit' || state === 'offline'
  box.setAttribute('role', state === 'loading' || state === 'answered' ? 'status' : alerting ? 'alert' : 'region')
  box.setAttribute('aria-busy', String(state === 'loading'))
  const nodes = [strip()]
  const hazard = view.path?.safety.some(row => row.reason === 'unsafe_request')
  const refusal = view.path?.safety.find(row =>
    ['source_selection', 'no_torque_value'].includes(row.rule))
  if (refusal || view.safety?.length) {
    const rule = hazard && view.items.find(item => item.kind === 'standard')
    const refusalText = hazard ? summary(view.text) || pair('unsafe_request').title
      : refusal && !view.safety.length ? pair(reason).body : ''
    const openRule = url => external(url, t('Read the rule', 'Ler a norma'), 'notice-link')
    nodes.push(h('section', { 'data-safety-notice': '', 'data-step': 'safety', role: 'note' },
      h('strong', {}, t('Safety', 'Segurança')),
      refusalText ? h('p', {}, refusalText,
        rule ? openRule(rule.link) : null) : null,
      view.safety.map(({text, url}) => h('p', {}, text, url ? openRule(url) : null))))
  }
  const withPath = state === 'answered' || state === 'empty' || state === 'refused'
  let label = t('Result', 'Resultado')
  if (state === 'idle') nodes.push(idleView())
  else if (state === 'loading') {
    label = t('Result, loading', 'Resultado, buscando')
    nodes.push(loadingView())
  } else if (state === 'answered') {
    label = t('Answer', 'Resposta')
    nodes.push(answerView(view))
  } else if (hazard) {
    const info = pair('unsafe_request')
    label = info.title
    nodes.push(panel('warn', BLOCK, label, '', info.body,
      h('div', {}, localQuestion(), answerItems(view.items)), [editButton(t('Edit the question', 'Editar a pergunta'))]))
  } else if (reason === 'torque_without_value') {
    const items = (Array.isArray(view.items) ? view.items : []).filter(item => item && typeof item === 'object')
    const withPage = items.filter(item => line(item.page) || httpsHref(item.link))
    const info = pair(withPage.length ? 'torque_without_value' : 'torque_without_page')
    label = info.title
    nodes.push(panel('warn', BLOCK, info.title,
      t('Reason: the sources have no torque value', 'Motivo: as fontes não têm valor de torque'),
      info.body, h('div', {}, localQuestion(), withPage.map(related)),
      withPage.length ? [] : [editButton(t('Add more detail', 'Acrescentar mais detalhes'))]))
  } else {
    const key = COPY[reason] ? reason : state === 'offline' ? 'network_error' : 'send_failed'
    const info = pair(key)
    label = info.title
    const kind = state === 'empty' ? 'neutral' : state === 'error' || state === 'offline' ? 'bad' : 'warn'
    const mark = state === 'empty' ? SEARCH : state === 'error' || state === 'offline' ? WARN : BLOCK
    const actions = []
    if (state === 'limit') actions.push(presetLink())
    else if (state === 'offline' || key === 'busy' || key === 'deadline_exceeded' || key === 'source_unavailable' || key === 'internal_error' || key === 'invalid_response')
      actions.push(againButton(), presetLink())
    else if (key !== 'question_too_long') actions.push(editButton(t('Edit the question', 'Editar a pergunta')))
    const outside = state === 'empty' || state === 'refused' ? localQuestion() : null
    nodes.push(panel(kind, mark, info.title, '', refusal ? '' : info.body, outside, actions))
  }
  if (withPath) nodes.push(pathTrail(view?.path))
  box.setAttribute('aria-label', label)
  box.replaceChildren(...nodes.filter(Boolean))
  $('source-submit').setAttribute('aria-disabled', String(state === 'loading' || $('source-field').classList.contains('over')))
  submitLabel(state === 'loading')
  if (pendingFocus && state !== 'loading') {
    pendingFocus = false
    box.focus({ preventScroll: true })
    box.scrollIntoView({block: 'start', behavior: 'instant'})
  }
}

const client = createClient(render)

function blockSend(reason, message) {
  $('source-field').classList.add('over')
  $('source-question').setAttribute('aria-invalid', 'true')
  $('source-question').setAttribute('aria-describedby', 'source-count source-error')
  const error = $('source-error')
  error.hidden = false
  error.textContent = message
  $('source-submit').setAttribute('aria-disabled', 'true')
  suppress = true
  client.reset()
  suppress = false
  render({ state: 'error', reason })
}

function recount() {
  const field = $('source-field')
  const question = $('source-question')
  const size = Array.from(question.value).length
  $('source-count').textContent = size + ' / 300'
  const over = validateQuestion(question.value) === 'question_too_long'
  field.classList.toggle('over', over)
  question.setAttribute('aria-invalid', String(over))
  question.setAttribute('aria-describedby', over ? 'source-count source-error' : 'source-count')
  $('source-error').hidden = !over
  if (over) {
    const extra = size - 300
    blockSend('question_too_long', t(
      extra + ' characters over the limit. Shorten the question to send it.',
      extra + ' caracteres acima do limite. Encurte a pergunta para enviar.'))
    return
  }
  $('source-submit').setAttribute('aria-disabled', String($('source-result').dataset.state === 'loading'))
  if ($('source-result').dataset.reason === 'question_too_long') render({ state: 'idle' })
}

function drop() {
  asked = ''
  pendingFocus = false
  client.reset()
}

function refresh() {
  translate()
  bindLinks()
  document.querySelector('nav.index').setAttribute('aria-label', t('Pages', 'Páginas'))
  document.title = t('Ask the real sources', 'Pergunte às fontes reais') + ' · Heavy Equipment GraphRAG'
  markSeals()
  drop()
  recount()
}

function sendQuestion() {
  if ($('source-submit').getAttribute('aria-disabled') === 'true') return
  asked = $('source-question').value
  pendingFocus = true
  client.ask({ question: asked, language: page.lang })
}

function edited() {
  if (asked !== $('source-question').value) drop()
  recount()
}

$('source-form').addEventListener('submit', event => {
  event.preventDefault()
  sendQuestion()
})

for (const chip of document.querySelectorAll('.chip')) {
  chip.addEventListener('click', () => {
    $('source-question').value = chip.textContent
    edited()
    $('source-question').focus()
  })
}

$('source-question').addEventListener('input', edited)

$('source-result').addEventListener('click', event => {
  if (event.target.closest('[data-show-all]')) return
  if (event.target.closest('[data-again]')) {
    if ($('source-submit').getAttribute('aria-disabled') === 'true') return
    sendQuestion()
  } else if (event.target.closest('.btn')) focusQuestion()
})

onLanguage(refresh)
refresh()
