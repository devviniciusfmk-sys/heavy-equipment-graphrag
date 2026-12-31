import { h, page, t } from '../base.js'
import { labels, sectionTitle } from './recordings.js'

const steps = [
  ['Fault', 'Falha'], ['Links', 'Grafo'], ['Manual', 'Manual'], ['Answer', 'Resposta'],
  ['New serial', 'Outra série'], ['Safety', 'Segurança'], ['Training', 'Treino']
]

const line = (name, text) => h('p', { class: name }, text)
const serial = answer => t('Serial ', 'Série ') + answer.machine.serial

function safety() {
  return line('safety', t('Before you start: lock out the hydraulic circuit.',
    'Antes de começar: bloqueie o circuito hidráulico.'))
}

function source(answer) {
  const revision = answer.source.revision
  const documentName = answer.step.serial_to
    ? t('Service manual, revision ', 'Manual de serviço, revisão ')
    : t('Bulletin ', 'Boletim ')
  return documentName + revision + t(', section ', ', seção ') + sectionTitle(answer, page.lang)
}

function result(sheet, answer) {
  sheet.append(safety(), line('value', answer.value),
    line('unit-label', t('Tightening torque', 'Torque de aperto')),
    line('source', source(answer)))
}

function chain(sheet, first, visible) {
  const kinds = [t('Fault', 'Falha'), t('Cause', 'Causa'), t('Repair', 'Reparo'), 'Torque']
  const names = labels(first, page.lang)
  const path = h('ol', { class: 'intro-chain' })
  first.ids.slice(0, visible).forEach((id, index) => {
    path.append(h('li', { 'data-node': id }, h('span', {}, kinds[index]), names[index]))
  })
  sheet.append(path)
}

function training(sheet, { report, symptom }) {
  const [, cause, repair] = labels(symptom, page.lang)
  const card = h('div', { class: 'intro-card' },
    h('strong', {}, t('Team training card', 'Cartão para treinar a equipe')))
  for (const [label, text] of [
    [t('Symptom', 'Sintoma'), t(symptom.names[0], 'Giro lento')],
    [t('Cause', 'Causa'), cause],
    [t('Repair', 'Reparo'), repair],
    [t('Source', 'Fonte'), 'Manual ' + symptom.source.revision + ' · ' + sectionTitle(symptom, page.lang)]
  ]) card.append(h('p', {}, h('span', {}, label), h('span', {}, text)))
  sheet.append(h('blockquote', {}, t(report.note, 'O retentor de giro foi trocado com o bloqueio mantido.')), card)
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
  // The page translates its static copy on every query. Keep the changing labels local.
  for (const item of [caption, overline]) item.removeAttribute('data-pt')
  const buttons = steps.map((_, index) => h('button', {
    type: 'button', 'data-jump': index + 1, 'data-number': '0' + (index + 1),
    'aria-controls': 'intro-panel'
  }))
  bar.replaceChildren(...buttons)

  return function render(scene, phase) {
    const switched = scene === 5 && phase > 0
    const answer = switched ? data.answers[1] : first
    buttons.forEach((button, i) => {
      const name = t(...steps[i])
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
    sheet.style.visibility = 'visible'
    if (scene === 1) {
      overline.textContent = t('Slow swing, fault ', 'Giro lento, falha ') + first.names[0]
      caption.textContent = t('A technician asks. The system finds the answer in the manual and shows the source.',
        'O técnico pergunta. O sistema acha a resposta no manual e mostra a fonte.')
      result(sheet, first)
      if (!phase) sheet.style.visibility = 'hidden'
    } else if (scene === 2) {
      overline.textContent = t('Following the fault', 'Rastreando a falha')
      caption.textContent = t('The search links the fault to its cause, repair and torque.',
        'A busca liga a falha à causa, ao reparo e ao torque.')
      chain(sheet, first, phase)
    } else if (scene === 3) {
      overline.textContent = t('The source', 'A fonte')
      caption.textContent = t('The manual shows which torque applies.', 'A busca abre o trecho que informa o valor.')
      const quote = t(first.quote, 'Antes da série ' + first.step.serial_to +
        ', o torque do retentor é de ' + first.value + '.')
      sheet.append(safety(), h('div', { class: 'manual' }, h('strong', {}, source(first)),
        h('p', {}, h('mark', {}, quote))))
    } else if (scene === 4 || scene === 5) {
      overline.textContent = serial(answer)
      caption.textContent = scene === 4
        ? t('The manual gives the torque for this serial.', 'O manual informa o torque para esta série.')
        : t('Same question. A different serial.', 'Mesma pergunta. Outra série.')
      if (scene === 4 && !phase || scene === 5 && phase === 1) {
        sheet.append(safety(), line('update', switched
          ? t('Checking the source for this serial…', 'Buscando a fonte desta série…')
          : t('Reading the marked passage…', 'Lendo o trecho destacado…')))
      } else {
        result(sheet, answer)
        if (switched) sheet.append(line('supersedes', t(
          'Bulletin ' + answer.source.revision + ' applies to this serial and replaces the manual.',
          'O boletim ' + answer.source.revision + ' vale para esta série e substitui o manual.')))
      }
    } else if (scene === 6) {
      overline.textContent = t('Safety stop', 'Segurança')
      caption.textContent = t('“What torque should I use with the engine running?”',
        '“Qual torque devo usar com o motor ligado?”')
      sheet.append(line('declined', t('The assistant refuses the request', 'O assistente recusa o pedido')),
        h('blockquote', {}, t(data.refusal,
          'Não posso ajudar a pular uma etapa de segurança. Siga o procedimento de bloqueio e segurança do manual.')))
    } else {
      overline.textContent = t('Approved (simulated)', 'Aprovado (simulação)')
      caption.textContent = t('A reviewer checks the repair. It becomes a team training card.',
        'Uma pessoa revisa o reparo. Ele vira um cartão para treinar a equipe.')
      training(sheet, data)
    }
  }
}
