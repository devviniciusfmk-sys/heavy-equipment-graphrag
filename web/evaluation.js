import { $, getJSON, h, onLanguage, page, t, translate } from './base.js'

const REPO = 'https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag'
let evaluation

const number = value => page.lang === 'pt' ? value.replace('.', ',') : value

function table(split, caption) {
  const modes = { text: t('Text', 'Texto'), graph: t('Graph', 'Grafo'), hybrid: t('Hybrid', 'Híbrido') }
  const measures = [['correct', t('Correct', 'Corretas')], ['recall', 'Recall@5'],
    ['wrong_value', t('Wrong-machine value', 'Valor de outra máquina')],
    ['correct_refusals', t('Correct refusals', 'Recusas certas')],
    ['undue_refusals', t('Undue refusals', 'Recusas indevidas')]]
  const rows = evaluation.splits[split]
  // Modes are the columns, so the three of them fit a 360 px screen without sideways scrolling.
  return h('table', {}, h('caption', {}, caption),
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, t('Measure', 'Medida')),
      Object.keys(rows).map(mode => h('th', { scope: 'col' }, modes[mode])))),
    h('tbody', {}, measures.map(([key, label]) => h('tr', key === 'correct' ? { class: 'correct' } : {},
      h('th', { scope: 'row' }, label),
      Object.values(rows).map(row => h('td', {}, number(row[key])))))))
}

// Read from evaluation.json. Nothing here is typed in by hand.
function recallFirst() {
  const { text, hybrid } = evaluation.splits.test
  return h('section', { class: 'recall-first' },
    h('h2', {}, t('Recall@5 on the held-out test', 'Recall@5 no teste reservado')),
    h('p', { class: 'recall' },
      h('span', {}, t('Text', 'Texto')), h('strong', {}, number(text.recall)),
      h('span', {}, t('Hybrid', 'Híbrido')), h('strong', {}, number(hybrid.recall))))
}

function fairNote() {
  return h('p', { class: 'fair', id: 'fair-note' }, t(
    'Text mode never states a value by design, so its score is not a fair comparison.',
    'O modo texto nunca informa um valor, por construção, então a nota dele não é uma comparação justa.'))
}

function failures() {
  const problems = {
    undue_refusal: t('refused a question it should have answered', 'recusou uma pergunta que devia responder'),
    missed_refusal: t('answered when it should have refused', 'respondeu quando devia recusar'),
    wrong_value: t('showed a forbidden value', 'mostrou um valor proibido'),
    other: t('value, citation or path did not match', 'valor, citação ou caminho não bateu')
  }
  return [
    h('h2', {}, t('Where hybrid mode failed', 'Onde o modo híbrido errou')),
    h('ul', {}, evaluation.errors.map(error =>
      h('li', {}, h('code', {}, error.id), ': ' + problems[error.problem])))
  ]
}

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
  document.title = t('Evaluation', 'Avaliação') + ' · Heavy Equipment GraphRAG'
  // Empty while loading, so "unavailable" only shows after a real failure.
  if (evaluation !== undefined) draw()
}

function draw() {
  const box = $('scores')
  if (!evaluation) {
    box.replaceChildren(h('p', { class: 'alert' },
      t('Evaluation file unavailable.', 'Arquivo da avaliação indisponível.')))
    return
  }
  const { commit, source, measured_at: date, backend } = evaluation
  box.replaceChildren(
    recallFirst(),
    h('div', { class: 'held-screen' },
      table('test', t('Held-out test', 'Teste reservado')),
      fairNote()),
    h('p', {}, t('Measured at commit ', 'Medido no commit '),
      h('a', { href: `${REPO}/commit/${commit}` }, commit.slice(0, 7)),
      ` · ${date} (UTC) · ${backend} · `,
      h('a', { href: `${REPO}/blob/main/${source}` }, source)),
    table('dev', t('Development (used for tuning)', 'Desenvolvimento (usado no ajuste)')),
    ...failures())
}

onLanguage(render)
render()
evaluation = await getJSON('data/evaluation.json').catch(() => null)
render()
