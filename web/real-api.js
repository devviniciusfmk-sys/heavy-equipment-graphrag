// Free questions stay on this origin, including when mounted below a path prefix.
const refusals = ['no_safe_reference', 'out_of_scope', 'ambiguous_source', 'torque_without_value']
const errors = ['invalid_type', 'unknown_field', 'empty_question', 'question_too_long',
  'body_too_large', 'invalid_request', 'method_not_allowed', 'unsupported_media_type',
  'busy', 'deadline_exceeded', 'source_unavailable', 'internal_error']
const invalid = {state: 'error', reason: 'invalid_response'}
const clean = s => typeof s === 'string' && !/[\p{Cc}\p{Cs}]/u.test(s)

export function validateQuestion(question, route = 'real') {
  if (route !== 'real' || !clean(question)) return 'invalid_type'
  if (Array.from(question).length > 300) return 'question_too_long'
  return question.trim() ? null : 'empty_question'
}

function link(value) {
  if (!clean(value) || !/^https:\/\//i.test(value)) return undefined
  try {
    const url = new URL(value)
    if (url.protocol === 'https:' && !url.username && !url.password) return url.href
  } catch { /* Invalid links stay absent. */ }
}

function source(item, torque) {
  if (!item || typeof item !== 'object') return null
  const {kind, title, page, pdf_page, section_id, text, citation, date, cited_rule} = item
  const base = {kind, link: link(item.link)}
  if (kind === 'card' && clean(page) && Number.isSafeInteger(pdf_page) && pdf_page > 0) {
    if (torque) return {...base, page, pdf_page}
    if (clean(section_id) && clean(title) && typeof text === 'string')
      return {...base, page, pdf_page, section_id, title, text}
  }
  if (torque || typeof text !== 'string') return null
  if (kind === 'standard' && clean(citation))
    return {...base, citation, text, scope_link: link(item.scope_link)}
  if (kind === 'case' && clean(cited_rule) && clean(date) && /^\d{4}-\d\d-\d\d$/.test(date))
    return {...base, date, cited_rule, text}
  return null
}

const list = value => Array.isArray(value) ? value : []
const present = value => clean(value) && value.trim().length > 0

// A path describes retrieval. Do not infer a stage from the question or answer items.
function publicPath(path) {
  if (!path) return null
  const machine = {model: path.machine?.model === 'M9 ACE' ? 'M9 ACE' : null, serial: null}
  const sections = list(path.sections)
    .filter(row => present(row?.id) && present(row.title))
    .map(({id, title}) => ({id, title}))
  const edges = list(path.edges)
    .filter(row => row && [row.source, row.relation, row.target, row.section].every(present))
    .map(({source, relation, target, section}) => ({source, relation, target, section}))
  const safety = list(path.safety)
    .filter(row => present(row?.rule) && present(row.reason))
    .map(({rule, reason}) => ({rule, reason}))
  const sources = []
  for (const row of list(path.sources)) {
    const href = link(row?.link)
    if (href && (row.page === null || present(row.page))) sources.push({page: row.page, link: href})
  }
  if (!machine.model && !sections.length && !edges.length && !safety.length && !sources.length)
    return null
  return {machine, sections, edges, safety, sources}
}

function project(language, data) {
  const {status, reason} = data ?? {}
  const refused = status === 'refused'
  if (refused ? !refusals.includes(reason) : status !== 'answered' || reason != null)
    return invalid
  if (data.origin !== 'real' || data.language !== language || !Array.isArray(data.items))
    return invalid
  const path = publicPath(data.path)
  // Never silently drop an advisory when the worker returns malformed safety data.
  if (data.path && Object.hasOwn(data.path, 'safety')) {
    const raw = data.path.safety
    if (!Array.isArray(raw) || raw.length !== list(path?.safety).length) return invalid
  }
  // Card copy is safe to display only with the worker's linked repair notice.
  const safety = []
  let hasRepairNotice = false
  for (const {rule, reason: message} of list(path?.safety)) {
    if (refused && ['source_selection', 'no_torque_value'].includes(rule)) continue
    if (rule === 'repair_lockout') {
      const url = message.split(/\s+/).at(-1)
      const text = message.slice(0, -url.length).trim()
      if (url !== 'https://www.ecfr.gov/current/title-30/section-56.14105' ||
          !/30 CFR 56\.14105\s+\p{L}/u.test(text)) return invalid
      safety.push({text, url})
      hasRepairNotice = true
    } else {
      safety.push({text: message})
    }
  }
  if (data.items.some(item => item?.kind === 'card') && !hasRepairNotice) return invalid
  if (refused) {
    // A hazardous request can carry both a general standard and a separately cited report.
    if (path?.safety.some(row => row.reason === 'unsafe_request')) {
      const items = data.items.map(item => source(item, false))
        .filter(item => item?.kind === 'standard' || item?.kind === 'case')
      const text = typeof data.text === 'string' ? data.text : ''
      return {state: 'refused', reason, items, text, path, safety}
    }
    if (reason === 'torque_without_value') {
      const items = data.items.map(item => source(item, true)).filter(Boolean)
      return {state: 'refused', reason, items, path, safety}
    }
    return {state: reason === 'no_safe_reference' ? 'empty' : 'refused', reason, path, safety}
  }
  const items = data.items.map(item => source(item, false))
  if (items.some(item => !item) || typeof data.text !== 'string') return invalid
  return items.length ? {state: 'answered', text: data.text, items, path, safety}
    : {state: 'empty', reason: 'no_safe_reference', path, safety}
}

async function decode(response, language) {
  const data = await response.json().catch(() => null)
  if (response.status === 429) {
    const daily = ['daily_total_limit', 'daily_visitor_limit'].includes(data?.reason)
    return {state: 'limit', reason: daily ? data.reason : 'short_limit'}
  }
  // The form has already checked the question. Other validation failures stay errors.
  if (response.status === 400 && data?.reason === 'invalid_request' && data.field === 'question')
    return {state: 'refused', reason: 'manual_text'}
  if (response.status !== 200) return errors.includes(data?.reason)
    ? {state: 'error', reason: data.reason} : invalid
  return project(language, data)
}

export function createClient(render) {
  let active
  function show(route, result) {
    render({route, reason: null, text: '', items: [], path: null, ...result})
  }
  function reset() {
    active?.abort()
    active = undefined
    show(null, {state: 'idle'})
  }
  async function ask(input) {
    active?.abort()
    active = undefined
    const {route = 'real', question, language} = input
    const reason = validateQuestion(question, route)
    if (reason || !['en', 'pt'].includes(language))
      return show('real', {state: 'error', reason: reason || 'invalid_type'})
    const encoded = JSON.stringify({question, language})
    if (new TextEncoder().encode(encoded).length > 2048)
      return show(route, {state: 'error', reason: 'body_too_large'})
    const controller = new AbortController()
    active = controller
    const timer = setTimeout(() => controller.abort(), 5000)
    show(route, {state: 'loading'})
    let result
    try {
      const response = await fetch('v1/real', {
        method: 'POST', mode: 'same-origin', redirect: 'error', credentials: 'omit',
        cache: 'no-store', referrerPolicy: 'no-referrer', signal: controller.signal,
        headers: {'Content-Type': 'application/json'}, body: encoded
      })
      result = await decode(response, language)
    } catch {
      result = {state: 'offline', reason: 'network_error'}
    } finally {
      clearTimeout(timer)
    }
    if (active !== controller) return
    active = undefined
    show(route, controller.signal.aborted ? {state: 'error', reason: 'deadline_exceeded'} : result)
  }
  return {ask, reset}
}
