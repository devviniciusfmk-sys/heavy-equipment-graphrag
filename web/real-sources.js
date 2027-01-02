// Real sources screens. The client owns the wire. A path is drawn only from view.path.
import { $, h } from './base.js'
import { createClient, validateQuestion } from './real-api.js'

import { reportDates, sourceMap } from './real-map.js'

const COPY = {
  manual_text: { title: 'Manual summaries and sources',
    body: 'We do not display the manual text. We show a summary in our own words and a link to the original page. If you meant something else, try rephrasing your question.' },
  no_safe_reference: { title: 'No approved source answers this',
    body: 'Try a specific component and symptom, a rule or a dated MSHA case.' },
  torque_without_value: { title: 'No torque value in the M9 cards',
    body: 'The reviewed cards provide no torque value. See the related page below.' },
  torque_without_page: { title: 'No torque value or matching page',
    body: 'The cards do not specify a torque value. Name the component to narrow the search.' },
  ambiguous_source: { title: 'Pick one source',
    body: 'This question mixes sources or matches more than one approved subject. Ask about one card, 30 CFR 56.14105, or one MSHA case.' },
  out_of_scope: { title: 'This page does not cover that',
    body: 'This route answers only the approved M9 cards, 30 CFR 56.14105, and the seven MSHA cases.' },
  short_limit: { title: 'Too many requests',
    body: 'Wait one minute and try again. Your question is still in the box.' },
  daily_visitor_limit: { title: 'Daily question limit reached',
    body: 'You reached today’s limit of questions on this page. The counter resets at midnight, Brasilia time (BRT). The preset questions on the fictional machine keep working.' },
  daily_total_limit: { title: 'The demo is full for today',
    body: 'The demo reached its total number of questions for today, across all visitors. It opens again at midnight, Brasilia time (BRT). It is not your fault. The preset questions on the fictional machine keep working.' },
  busy: { title: 'The service is busy',
    body: 'Too many people are asking at once. Wait a few seconds and try again. Your question is still in the box and was not saved anywhere.' },
  deadline_exceeded: { title: 'The service ran out of time',
    body: 'The request took too long. Try again. Your question is still in the box and was not saved anywhere.' },
  source_unavailable: { title: 'The source is unavailable',
    body: 'The source could not be read. Try again later. Your question is still in the box and was not saved anywhere.' },
  internal_error: { title: 'The service had an error',
    body: 'The request failed. Try again. Your question is still in the box and was not saved anywhere.' },
  invalid_response: { title: 'The response could not be shown',
    body: 'The response was not in the expected shape, so nothing from it is shown. Try again.' },
  network_error: { title: 'No connection',
    body: 'The request could not be completed. Check your internet connection and try again. Your question is still in the box.' },
  question_too_long: { title: 'The question is too long',
    body: 'Nothing was sent. Shorten the question to 300 characters or less and ask again.' },
  empty_question: { title: 'Enter a question',
    body: 'Describe a component and a symptom.' },
  invalid_type: { title: 'Check your question',
    body: 'Use one line without control characters.' },
  unsafe_request: { title: 'I can’t guide this hazardous work',
    body: 'See the general rule and the separate incident report below.' },
  send_failed: { title: 'The question could not be sent',
    body: 'Change the question and ask again. Nothing was stored in this browser.' }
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
  return COPY[key] || COPY.send_failed
}

function external(href, label, className) {
  const safe = httpsHref(href)
  if (!safe) return null
  return h('a', { class: className, href: safe, target: '_blank', rel: 'noopener noreferrer' },
    label, icon(EXTERNAL), h('span', { class: 'sr' }, '(opens in a new tab)'))
}

function editButton(label) {
  return h('button', { class: 'btn', type: 'button' }, label)
}

function presetLink() {
  return h('a', { class: 'btn ghost', href: 'index.html#presets' }, 'Use the preset questions')
}

function againButton() {
  return h('button', { class: 'btn', type: 'button', 'data-again': 'true' }, 'Try again')
}

const questionField = $('source-question')

function focusQuestion(event) {
  // Keep the ring for keyboard and synthetic clicks with a zero click count.
  questionField.toggleAttribute('data-pointer', event.detail > 0)
  questionField.focus()
}

function submitLabel(busy) {
  const label = $('source-submit-label')
  label.textContent = busy
    ? 'Searching…'
    : 'Ask the real sources'
}

function sourceLine() {
  return 'Real sources · M9 cards, 30 CFR 56.14105, MSHA'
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
  if (printed) bits.push(h('span', {}, 'Printed page ' + printed))
  if (Number.isSafeInteger(item.pdf_page) && item.pdf_page > 0)
    bits.push(h('span', {}, 'PDF page ' + item.pdf_page))
  if (item.kind === 'case' && line(item.cited_rule))
    bits.push(h('span', {}, 'Rule cited · ' + item.cited_rule))
  return bits.length ? h('p', { class: 'itemmeta' }, bits) : null
}

function itemArticle(item, lead, number) {
  const title = item.kind === 'case'
    ? 'Incident on ' + reportDates(item.date)
    : line(item.title) || line(item.citation)
  const text = summary(item.text)
  const repeated = text && (text === lead || lead.startsWith(text.replace(/\.$/, '') + ' (p'))
  const kind = item.kind === 'standard'
    ? 'Rule'
    : item.kind === 'case' ? 'MSHA case' : 'M9 card'
  const index = item.kind === 'card' && number ? ' ' + number : ''
  const standardLabel = ecfrHost(item.link)
    ? 'Open the rule (eCFR)'
    : 'Open the original'
  const links = h('div', { class: 'links' },
    external(item.link, item.kind === 'case'
      ? 'Open the final report'
      : item.kind === 'standard' ? standardLabel
      : 'Open the original page', 'orig'),
    external(item.scope_link, 'Open the scope', 'orig'))
  return h('article', { class: 'item' },
    h('p', { class: 'kind' }, kind + index),
    title ? h('h3', { class: 'itemtitle' }, title) : null,
    lead ? h('p', { class: 'lead' }, lead) : null,
    !repeated && text ? h('p', { class: 'itemtext' }, text) : null,
    meta(item),
    links)
}

function localQuestion() {
  if (!asked) return null
  return h('p', { class: 'localq' },
    h('b', {}, 'Question sent'),
    asked)
}

function pathTrail(view) {
  const {path, items} = view
  if (!path) return null
  const diagrams = sourceMap(path, items)
  const sources = path.sources.filter(src => !view.safety.some(rule => rule.url === src.link))
  if (!diagrams.length && !sources.length) return null
  const links = sources.map(({page, link}, index) => {
    const report = items.find(item => item.kind === 'case' && item.link === link)
    const label = page ? 'Page ' + page
      : report ? 'Report ' + reportDates(report.date)
      : ecfrHost(link) ? 'Federal rule'
      : 'Source ' + (index + 1)
    const anchor = external(link, label, 'map-link')
    anchor.dataset.step = 'source'
    return anchor
  })
  return h('aside', {class: 'trail'},
    diagrams.length ? localQuestion() : null,
    ...diagrams,
    links.length ? h('div', {class: 'map-end'},
      h('h3', {}, 'Original sources'), links) : null)
}

function related(item) {
  const title = line(item.title) || line(item.citation)
  return h('div', { class: 'relpage' },
    h('p', { class: 'kind' }, 'Related page · not a torque value'),
    title ? h('p', { class: 'itemtitle' }, title) : null,
    meta(item),
    external(item.link, 'Open the original page', 'orig'))
}

function idleView() {
  return h('div', { class: 'empty' },
    h('h2', {}, 'How to read an answer'),
    h('ul', { class: 'tiles' },
      h('li', {}, h('strong', {}, 'The source, every time'),
        h('span', {}, 'Each answer has a link to the original page, rule or report.')),
      h('li', {}, h('strong', {}, 'The path it followed'),
        h('span', {}, 'You see the steps that arrived. A step that did not arrive is not drawn.')),
      h('li', {}, h('strong', {}, 'No made-up values'),
        h('span', {}, 'If the sources do not say it, the page says so. It never guesses a number.'))),
    h('p', {}, 'Your answer appears here.'))
}

function loadingView() {
  return h('div', { class: 'resgrid' },
    h('section', { class: 'items' },
      h('div', { class: 'working' },
        h('span', { class: 'bars', 'aria-hidden': 'true' }, h('i'), h('i'), h('i')),
        h('span', {}, 'Searching the approved sources…')),
      h('p', {}, 'This can take a few seconds. Your question stays in the box.')))
}

function answerItems(items, lead = '') {
  const articles = items.map((item, i) => itemArticle(item,
    i === 0 ? lead : '', items.length > 1 ? i + 1 : 0))
  if (articles.length <= 3) return articles
  const extra = h('div', { id: 'source-items', hidden: '' }, articles.slice(3))
  const label = 'Show all' + ' (' + articles.length + ')'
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
    toggle.textContent = extra.hidden ? label : 'Show less'
    toggle.focus()
  })
  return [...articles.slice(0, 3), toggle, extra]
}

function answerView(view) {
  const items = (Array.isArray(view.items) ? view.items : []).filter(item => item && typeof item === 'object')
  const lead = summary(view.text)
  return h('div', { class: 'resgrid' },
    h('section', { class: 'items' },
      h('h2', {}, 'Answer'),
      view.path?.edges.length ? null : localQuestion(),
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
  const guidance = !hazard && ['no_safe_reference', 'out_of_scope', 'ambiguous_source',
    'torque_without_value'].includes(reason)
  const torque = reason === 'torque_without_value'
    ? view.items.filter(item => line(item.page) || httpsHref(item.link)) : null
  const copyKey = torque?.length === 0 ? 'torque_without_page' : reason
  if (hazard || view.safety?.length) {
    const rule = hazard && view.items.find(item => item.kind === 'standard')
    const refusalText = hazard ? reportDates(summary(view.text)) || pair('unsafe_request').title : ''
    const openRule = url => external(url, 'Read the rule', 'notice-link')
    nodes.push(h('section', { 'data-safety-notice': '', 'data-step': 'safety', role: 'note' },
      h('strong', {}, 'Safety'),
      refusalText ? h('p', {}, refusalText,
        rule ? openRule(rule.link) : null) : null,
      view.safety.map(({text, url}) => h('p', {}, text, url ? openRule(url) : null))))
  }
  if (guidance) {
    nodes.push(h('section', { 'data-guidance': '', role: 'note' },
      h('strong', {}, 'How to ask'),
      h('p', {}, pair(copyKey).body)))
  }
  const withPath = state === 'answered' || state === 'empty' || state === 'refused'
  let label = 'Result'
  if (state === 'idle') nodes.push(idleView())
  else if (state === 'loading') {
    label = 'Result, loading'
    nodes.push(loadingView())
  } else if (state === 'answered') {
    label = 'Answer'
    nodes.push(answerView(view))
  } else if (hazard) {
    const info = pair('unsafe_request')
    label = info.title
    nodes.push(panel('warn', BLOCK, label, '', info.body,
      h('div', {class: 'references'}, view.path?.edges.length ? null : localQuestion(), answerItems(view.items)), [editButton('Edit the question')]))
  } else if (torque) {
    const info = pair(copyKey)
    label = info.title
    nodes.push(panel('warn', BLOCK, info.title,
      'Reason: the sources have no torque value',
      '', h('div', {}, view.path?.edges.length ? null : localQuestion(), torque.map(related)),
      torque.length ? [] : [editButton('Add more detail')]))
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
    else if (key !== 'question_too_long') actions.push(editButton('Edit the question'))
    const outside = state === 'empty' || state === 'refused' ? localQuestion() : null
    nodes.push(panel(kind, mark, info.title, '', guidance ? '' : info.body, outside, actions))
  }
  if (withPath) nodes.push(pathTrail(view))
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
    blockSend('question_too_long', extra + ' characters over the limit. Shorten the question to send it.')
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
  document.title = 'Ask the real sources' + ' · Heavy Equipment GraphRAG'
  markSeals()
  drop()
  recount()
}

function sendQuestion() {
  if ($('source-submit').getAttribute('aria-disabled') === 'true') return
  asked = $('source-question').value
  pendingFocus = true
  client.ask({ question: asked, language: 'en' })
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
  chip.addEventListener('click', event => {
    questionField.value = chip.textContent
    edited()
    focusQuestion(event)
  })
}

questionField.addEventListener('input', edited)

// A clicked textarea matches :focus-visible even while the user types.
// Mark only this focus, including clicks forwarded by its wrapping label.
questionField.addEventListener('mousedown', event => {
  if (event.button === 0) questionField.setAttribute('data-pointer', '')
})
$('source-field').addEventListener('click', event => {
  if (event.target !== questionField) questionField.toggleAttribute('data-pointer', event.detail > 0)
})
questionField.addEventListener('blur', () => questionField.removeAttribute('data-pointer'))

$('source-result').addEventListener('click', event => {
  if (event.target.closest('[data-show-all]')) return
  if (event.target.closest('[data-again]')) {
    if ($('source-submit').getAttribute('aria-disabled') === 'true') return
    sendQuestion()
  } else if (event.target.closest('.btn')) focusQuestion(event)
})

refresh()
