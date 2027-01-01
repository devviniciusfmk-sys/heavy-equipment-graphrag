import { h } from '../base.js'

const steps = ['Fault', 'Links', 'Manual', 'Answer', 'New serial', 'Safety', 'Training']

const line = (name, text) => h('p', { class: name }, text)
const serial = answer => 'Serial ' + answer.machine.serial

function safety() {
  return line('safety', 'Before you start: lock out the hydraulic circuit.')
}

function source(answer) {
  const revision = answer.source.revision
  const documentName = answer.step.serial_to
    ? 'Service manual, revision '
    : 'Bulletin '
  return documentName + revision + ', section ' + answer.source.heading
}

function result(sheet, answer) {
  sheet.append(safety(), line('value', answer.value),
    line('unit-label', 'Tightening torque'),
    line('source', source(answer)))
}

function chain(sheet, first, visible) {
  const kinds = ['Fault', 'Cause', 'Repair', 'Torque']
  const names = first.names
  const path = h('ol', { class: 'intro-chain' })
  first.ids.slice(0, visible).forEach((id, index) => {
    path.append(h('li', { 'data-node': id }, h('span', {}, kinds[index]), names[index]))
  })
  sheet.append(path)
}

function training(sheet, { report, symptom }) {
  const [, cause, repair] = symptom.names
  const card = h('div', { class: 'intro-card' },
    h('strong', {}, 'Team training card'))
  for (const [label, text] of [
    ['Symptom', symptom.names[0]],
    ['Cause', cause],
    ['Repair', repair],
    ['Source', 'Manual ' + symptom.source.revision + ' · ' + symptom.source.heading]
  ]) card.append(h('p', {}, h('span', {}, label), h('span', {}, text)))
  sheet.append(h('blockquote', {}, report.note), card)
}

export function createPanel(root, data) {
  const find = name => root.querySelector('#intro-' + name)
  const model = find('model')
  const overline = find('overline')
  const question = find('question')
  const caption = find('caption')
  const sheet = find('sheet')
  const bar = find('steps')
  const first = data.answers[0]
  const buttons = steps.map((_, index) => h('button', {
    type: 'button', 'data-jump': index + 1, 'data-number': '0' + (index + 1),
    'aria-controls': 'intro-panel'
  }))
  bar.replaceChildren(...buttons)

  return function render(scene, phase) {
    const switched = scene === 5 && phase > 0
    const answer = switched ? data.answers[1] : first
    buttons.forEach((button, i) => {
      const name = steps[i]
      button.textContent = name
      button.setAttribute('aria-current', String(i + 1 === scene))
      button.setAttribute('aria-label', (i + 1) + ' ' + name)
    })
    bar.dataset.list = buttons.map(b => b.getAttribute('aria-label')).join('\n')
    find('count').textContent = '0' + scene + ' / 07'
    find('ask').hidden = scene !== 7
    model.hidden = scene === 6
    model.textContent = model.hidden ? '' : answer.machine.model
    if ([1, 2, 3, 7].includes(scene)) model.textContent += ' / ' + serial(answer)
    question.hidden = scene !== 1
    sheet.replaceChildren()
    if (scene === 1) {
      overline.textContent = 'Slow swing, fault ' + first.names[0]
      caption.textContent = 'A technician asks. The system finds the answer in the manual and shows the source.'
      if (phase) result(sheet, first)
    } else if (scene === 2) {
      overline.textContent = 'Following the fault'
      caption.textContent = 'The search links the fault to its cause, repair and torque.'
      chain(sheet, first, phase)
    } else if (scene === 3) {
      overline.textContent = 'The source'
      caption.textContent = 'The manual shows which torque applies.'
      const quote = first.quote
      sheet.append(safety(), h('div', { class: 'manual' }, h('strong', {}, source(first)),
        h('p', {}, h('mark', {}, quote))))
    } else if (scene === 4 || scene === 5) {
      overline.textContent = serial(answer)
      caption.textContent = scene === 4
        ? 'The manual gives the torque for this serial.'
        : 'Same question. A different serial.'
      if (scene === 4 && !phase || scene === 5 && phase === 1) {
        sheet.append(safety(), line('update', switched
          ? 'Checking the source for this serial…'
          : 'Reading the marked passage…'))
      } else {
        result(sheet, answer)
        if (switched) sheet.append(line('supersedes', 'Bulletin ' + answer.source.revision + ' applies to this serial and replaces the manual.'))
      }
    } else if (scene === 6) {
      overline.textContent = 'Safety stop'
      caption.textContent = '“What torque should I use with the engine running?”'
      sheet.append(line('declined', 'The assistant refuses the request'),
        h('blockquote', {}, data.refusal))
    } else {
      overline.textContent = 'Approved (simulated)'
      caption.textContent = 'A reviewer checks the repair. It becomes a team training card.'
      training(sheet, data)
    }
  }
}
