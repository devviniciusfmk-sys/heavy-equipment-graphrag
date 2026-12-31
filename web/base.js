// Shared by every page. Text is inserted as text, never as markup.
export const $ = id => document.getElementById(id)
export const page = { lang: new URLSearchParams(location.search).get('lang') === 'pt' ? 'pt' : 'en' }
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

// Static text is written in English, with the Portuguese version in data-pt.
export function translate() {
  document.documentElement.lang = page.lang === 'pt' ? 'pt-BR' : 'en'
  for (const node of document.querySelectorAll('[data-pt]')) {
    node.dataset.en ??= node.textContent
    node.textContent = t(node.dataset.en, node.dataset.pt)
  }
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

export function onLanguage(render) {
  for (const button of document.querySelectorAll('[data-lang]')) {
    button.addEventListener('click', () => {
      page.lang = button.dataset.lang
      history.replaceState(null, '', page.lang === 'pt' ? '?lang=pt' : location.pathname)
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
