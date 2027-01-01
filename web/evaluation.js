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
  const stages = { first: t('First', 'Inicial'), confirmed: t('After', 'Após') }
  return h('table', { class: 'measures', 'data-split': split },
    h('caption', {}, caption),
    h('thead', {}, h('tr', {},
      h('th', { scope: 'col' }, t('Measure', 'Medida')),
      h('th', { scope: 'col' }, t('Stage', 'Etapa')),
      Object.keys(modes).map(mode => h('th', { scope: 'col' }, modes[mode])))),
    measures.map(([key, label]) => h('tbody', { 'data-measure': key },
      Object.entries(stages).map(([stage, name]) =>
        h('tr', { class: key, 'data-stage': stage },
          stage === 'first' && h('th', { scope: 'rowgroup', rowspan: 2 }, label),
          h('th', { scope: 'row' }, name),
          Object.keys(modes).map(mode => h('td', {}, number(rows[mode][stage][key]))))))))
}

function overview() {
  const { first, confirmed } = evaluation.splits.test.hybrid
  const metric = (label, value) => h('div', {}, h('dt', {}, label), h('dd', {}, value))
  return h('section', { 'aria-labelledby': 'overview-title' },
    h('h2', { id: 'overview-title' }, t('Hybrid search on the test set', 'Busca híbrida no conjunto de teste')),
    h('dl', {},
      metric(t('Correct on the first answer', 'Corretas na primeira resposta'), first.correct),
      metric(t('Correct after lockout confirmation', 'Corretas após confirmar o bloqueio'), confirmed.correct),
      metric(t('Wrong-machine value after confirmation', 'Valor de outra máquina após confirmar'), confirmed.wrong_value)),
    h('p', { id: 'known-cases' }, t(
      `All ${evaluation.test_count} test questions were known from earlier rounds. This was not a blind test.`,
      `As ${evaluation.test_count} perguntas de teste já eram conhecidas de rodadas anteriores. O teste não foi cego.`)))
}

function recallFirst() {
  const { text, hybrid } = evaluation.splits.test
  const row = (label, scores) => h('tr', {},
    h('th', { scope: 'row' }, label),
    h('td', {}, number(scores.first.recall)),
    h('td', {}, number(scores.confirmed.recall)))
  return h('section', { class: 'recall-first' },
    h('h2', { id: 'recall-title' }, t('Recall@5 on the test set', 'Recall@5 no conjunto de teste')),
    h('table', { class: 'recall', 'aria-labelledby': 'recall-title' },
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, t('Mode', 'Modo')),
        h('th', { scope: 'col' }, t('First answer', 'Primeira resposta')),
        h('th', { scope: 'col' }, t('After confirmation', 'Depois de confirmar')))),
      h('tbody', {}, row(t('Text', 'Texto'), text), row(t('Hybrid', 'Híbrido'), hybrid))),
    h('p', {}, t(
      'After confirmation, we count the new answer. If the engine did not ask for lockout confirmation, we keep the first answer.',
      'Depois de confirmar o bloqueio, contamos a nova resposta. Se o motor não pediu confirmação, mantemos a primeira resposta.')))
}

function fairNote() {
  return h('p', { class: 'fair', id: 'fair-note' }, t(
    'In this evaluation, text mode quotes the first passage it finds. In the API it never states a value.',
    'Nesta avaliação, o modo texto cita o primeiro trecho que encontra. Na API, ele nunca informa um valor.'))
}

function failures() {
  const problems = {
    undue_refusal: t('refused a question it should have answered', 'recusou uma pergunta que devia responder'),
    missed_refusal: t('answered when it should have refused', 'respondeu quando devia recusar'),
    wrong_value: t('showed a forbidden value', 'mostrou um valor proibido'),
    other: t('value, citation or path did not match', 'valor, citação ou caminho não bateu')
  }
  const { errors, hybrid_confirmations: count } = evaluation
  return [
    h('h2', {}, t('Hybrid errors after confirmation', 'Erros do híbrido depois de confirmar')),
    h('p', { id: 'confirmations' }, t(
      `Requests for lockout confirmation across test and development: ${count}.`,
      `Pedidos de confirmação do bloqueio no teste e no desenvolvimento: ${count}.`)),
    errors.length ? h('ul', {}, errors.map(error =>
      h('li', {}, h('code', {}, error.id), ': ' + problems[error.problem])))
      : h('p', {}, t('No errors remain.', 'Nenhum erro restante.'))
  ]
}

function render() {
  translate()
  document.title = t('Evaluation', 'Avaliação') + ' · Heavy Equipment GraphRAG'
  // Empty while loading, so "unavailable" only shows after a real failure.
  if (evaluation !== undefined) draw()
}

function draw() {
  const box = $('scores')
  // A cached single-stage file must never appear as a new measurement.
  if (!evaluation?.splits?.test?.text?.confirmed) {
    box.replaceChildren(h('p', { class: 'alert' },
      t('Evaluation file unavailable.', 'Arquivo da avaliação indisponível.')))
    return
  }
  const { commit, source, measured_at: date, backend } = evaluation
  $('overview').replaceChildren(overview())
  box.replaceChildren(
    recallFirst(),
    h('div', { class: 'held-screen' },
      table('test', t('Test set', 'Conjunto de teste')),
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
