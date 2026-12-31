// Shared by every page. Text is inserted as text, never as markup.
export const $ = id => document.getElementById(id)

// ?lang wins, then the explicit button choice, then the browser. Only pt and pt-* are Portuguese.
const CHOICE = 'lang'

function asLanguage(value, otherIsEnglish) {
  if (typeof value !== 'string') return null
  const code = value.trim().toLowerCase().replace(/_/g, '-')
  if (!code) return null
  if (code === 'pt' || code.startsWith('pt-')) return 'pt'
  if (code === 'en' || code.startsWith('en-')) return 'en'
  return otherIsEnglish ? 'en' : null
}

function queryLanguage() {
  const params = new URLSearchParams(location.search)
  if (!params.has('lang')) return null
  return asLanguage(params.get('lang'), true)
}

function savedChoice() {
  try {
    const value = localStorage.getItem(CHOICE)
    return value === 'pt' || value === 'en' ? value : null
  } catch {
    return null
  }
}

function browserLanguage() {
  return asLanguage(navigator.language, true) || 'en'
}

export const page = { lang: queryLanguage() ?? savedChoice() ?? browserLanguage() }
document.documentElement.lang = page.lang === 'pt' ? 'pt-BR' : 'en'

export const t = (en, pt) => page.lang === 'pt' ? pt : en

export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag)
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined) continue
    if (key === 'class') node.className = value
    else node.setAttribute(key, value)
  }
  node.append(...children.flat().filter(child => child !== null && child !== undefined && child !== false))
  return node
}

export async function getJSON(url, options = {}) {
  const response = await fetch(url, { signal: AbortSignal.timeout(8000), ...options })
  if (!response.ok) throw Object.assign(new Error(url), { status: response.status })
  return response.json()
}

// Resolve a relative page under the same deployment prefix, before any fragment.
export function pageHref(file) {
  const [path, hash] = file.split('#')
  return path + (page.lang === 'pt' ? '?lang=pt' : '') + (hash ? '#' + hash : '')
}

// Static text is written in English, with the Portuguese version in data-pt.
export function translate() {
  document.documentElement.lang = page.lang === 'pt' ? 'pt-BR' : 'en'
  for (const node of document.querySelectorAll('[data-pt]')) {
    node.dataset.en ??= node.textContent
    node.textContent = t(node.dataset.en, node.dataset.pt)
  }
  for (const link of document.querySelectorAll('a[data-page]'))
    link.setAttribute('href', pageHref(link.dataset.page))
  for (const node of document.querySelectorAll('[data-pt-href]')) {
    node.dataset.enHref ??= node.getAttribute('href')
    node.setAttribute('href', t(node.dataset.enHref, node.dataset.ptHref))
  }
  for (const node of document.querySelectorAll('[data-pt-label]')) {
    node.dataset.enLabel ??= node.getAttribute('aria-label')
    node.setAttribute('aria-label', t(node.dataset.enLabel, node.dataset.ptLabel))
  }
  for (const node of document.querySelectorAll('[data-only]'))
    node.hidden = node.dataset.only !== page.lang
  for (const button of document.querySelectorAll('[data-lang]'))
    button.setAttribute('aria-pressed', String(button.dataset.lang === page.lang))
}

function remember(lang) {
  try { localStorage.setItem(CHOICE, lang) } catch { /* this view keeps the click */ }
}

export function onLanguage(render) {
  for (const button of document.querySelectorAll('[data-lang]')) {
    button.addEventListener('click', () => {
      page.lang = button.dataset.lang === 'pt' ? 'pt' : 'en'
      remember(page.lang)
      const next = new URL(location.href)
      if (page.lang === 'pt') next.searchParams.set('lang', 'pt')
      else next.searchParams.delete('lang')
      history.replaceState(null, '', next.pathname + next.search + next.hash)
      translate()
      render()
    })
  }
}

// The manual is metric. US units are worked out here from that value and marked as converted.
const US = { 'N·m': [0.737562, 'lb-ft'], kPa: [0.145038, 'psi'] }
export function measured(text) {
  const parts = []
  let at = 0
  for (const match of text.matchAll(/(\d+(?:\.\d+)?)[ \u00a0](N·m|kPa)(?!\w)/g)) {
    const [whole, value, unit] = match
    const [factor, us] = US[unit]
    parts.push(text.slice(at, match.index), whole.replace(' ', '\u00a0'), ' ', h('small', { class: 'converted' },
      `(${Math.round(value * factor)}\u00a0${us}, ${t('converted', 'convertido')})`))
    at = match.index + whole.length
  }
  parts.push(text.slice(at))
  return parts.filter(Boolean)
}
