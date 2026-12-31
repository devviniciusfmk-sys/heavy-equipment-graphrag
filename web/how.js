import { onLanguage, t, translate } from './base.js'

function render() {
  translate()
  document.querySelector('nav.index').setAttribute('aria-label', t('Pages', 'Páginas'))
  document.title = t('How it works', 'Como funciona') + ' · Heavy Equipment GraphRAG'
}

onLanguage(render)
render()
// Translating changes the height of the page, so go back to the linked section.
if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
