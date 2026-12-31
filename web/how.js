import { onLanguage, page, t, translate } from './base.js'

// The language only travels in the URL, so links between pages have to carry it.
function links() {
  for (const link of document.querySelectorAll('a[data-page]')) {
    const [path, hash] = link.dataset.page.split('#')
    link.setAttribute('href', path + (page.lang === 'pt' ? '?lang=pt' : '') + (hash ? '#' + hash : ''))
  }
}

function render() {
  translate()
  links()
  document.querySelector('nav.index').setAttribute('aria-label', t('Pages', 'Páginas'))
  document.title = t('How it works', 'Como funciona') + ' · Heavy Equipment GraphRAG'
}

onLanguage(render)
render()
// Translating changes the height of the page, so go back to the linked section.
if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
