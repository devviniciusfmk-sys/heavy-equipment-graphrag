import { $, getJSON, h } from './base.js'

const REPO = 'https://github.com/devviniciusfmk-sys/heavy-equipment-graphrag'
let evaluation

function table(split, caption) {
  const modes = { text: 'Text', graph: 'Graph', hybrid: 'Hybrid' }
  const measures = [['correct', 'Correct'], ['recall', 'Recall@5'],
    ['wrong_value', 'Wrong-machine value'],
    ['correct_refusals', 'Correct refusals'],
    ['undue_refusals', 'Undue refusals']]
  const rows = evaluation.splits[split]
  const stages = { first: 'First', confirmed: 'After' }
  return h('table', { class: 'measures', 'data-split': split },
    h('caption', {}, caption),
    h('thead', {}, h('tr', {},
      h('th', { scope: 'col' }, 'Measure'),
      h('th', { scope: 'col' }, 'Stage'),
      Object.keys(modes).map(mode => h('th', { scope: 'col' }, modes[mode])))),
    measures.map(([key, label]) => h('tbody', { 'data-measure': key },
      Object.entries(stages).map(([stage, name]) =>
        h('tr', { class: key, 'data-stage': stage },
          stage === 'first' && h('th', { scope: 'rowgroup', rowspan: 2 }, label),
          h('th', { scope: 'row' }, name),
          Object.keys(modes).map(mode => h('td', {}, rows[mode][stage][key])))))))
}

function overview() {
  const { first, confirmed } = evaluation.splits.test.hybrid
  const metric = (label, value) => h('div', {}, h('dt', {}, label), h('dd', {}, value))
  return h('section', { 'aria-labelledby': 'overview-title' },
    h('h2', { id: 'overview-title' }, 'Hybrid search on the test set'),
    h('dl', {},
      metric('Correct on the first answer', first.correct),
      metric('Correct after lockout confirmation', confirmed.correct),
      metric('Wrong-machine value after confirmation', confirmed.wrong_value)),
    h('p', { id: 'known-cases' }, `All ${evaluation.test_count} test questions were known from earlier rounds. This was not a blind test.`))
}

function recallFirst() {
  const { text, hybrid } = evaluation.splits.test
  const row = (label, scores) => h('tr', {},
    h('th', { scope: 'row' }, label),
    h('td', {}, scores.first.recall),
    h('td', {}, scores.confirmed.recall))
  return h('section', { class: 'recall-first' },
    h('h2', { id: 'recall-title' }, 'Recall@5 on the test set'),
    h('table', { class: 'recall', 'aria-labelledby': 'recall-title' },
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, 'Mode'),
        h('th', { scope: 'col' }, 'First answer'),
        h('th', { scope: 'col' }, 'After confirmation'))),
      h('tbody', {}, row('Text', text), row('Hybrid', hybrid))),
    h('p', {}, 'After confirmation, we count the new answer. If the engine did not ask for lockout confirmation, we keep the first answer.'))
}

function fairNote() {
  return h('p', { class: 'fair', id: 'fair-note' }, 'In this evaluation, text mode quotes the first passage it finds. In the API it never states a value.')
}

function failures() {
  const problems = {
    undue_refusal: 'refused a question it should have answered',
    missed_refusal: 'answered when it should have refused',
    wrong_value: 'showed a forbidden value',
    other: 'value, citation or path did not match'
  }
  const { errors, hybrid_confirmations: count } = evaluation
  return [
    h('h2', {}, 'Hybrid errors after confirmation'),
    h('p', { id: 'confirmations' }, `Requests for lockout confirmation across test and development: ${count}.`),
    errors.length ? h('ul', {}, errors.map(error =>
      h('li', {}, h('code', {}, error.id), ': ' + problems[error.problem])))
      : h('p', {}, 'No errors remain.')
  ]
}

function draw() {
  const box = $('scores')
  // A cached single-stage file must never appear as a new measurement.
  if (!evaluation?.splits?.test?.text?.confirmed) {
    box.replaceChildren(h('p', { class: 'alert' },
      'Evaluation file unavailable.'))
    return
  }
  const { commit, source, measured_at: date, backend } = evaluation
  $('overview').replaceChildren(overview())
  box.replaceChildren(
    recallFirst(),
    h('div', { class: 'held-screen' },
      table('test', 'Test set'),
      fairNote()),
    h('p', {}, 'Measured at commit ',
      h('a', { href: `${REPO}/commit/${commit}` }, commit.slice(0, 7)),
      ` · ${date} (UTC) · ${backend} · `,
      h('a', { href: `${REPO}/blob/main/${source}` }, source)),
    table('dev', 'Development (used for tuning)'),
    ...failures())
}

evaluation = await getJSON('data/evaluation.json').catch(() => null)
draw()
