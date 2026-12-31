// Each branch corresponds to one relationship. The input and sources are context.
import { h, t } from './base.js'

// Calendar dates in incident reports have no local time or time zone.
export function reportDates(text) {
  return text.replace(/\b\d{4}-\d{2}-\d{2}\b/g, iso => {
    const day = new Date(iso + 'T00:00:00Z')
    if (Number.isNaN(day.getTime()) || !day.toISOString().startsWith(iso)) return iso
    return day.toLocaleDateString(t('en-US', 'pt-BR'), {
      timeZone: 'UTC', month: t('short', '2-digit'), day: t('numeric', '2-digit'), year: 'numeric'
    })
  })
}

function caption(relation) {
  switch (relation) {
    case 'SECTION': return t('Machine', 'Máquina')
    case 'ON_PAGE': return t('Page', 'Página')
    case 'DESCRIBES': return t('Symptom', 'Sintoma')
    case 'COMPONENT': return t('Component', 'Componente')
    case 'CHECK': return t('Check', 'Verificação')
    case 'CITES': return t('Rule cited', 'Norma citada')
    default: return t('Related detail', 'Detalhe relacionado')
  }
}

function display(value) {
  return /_|^[A-Z]{3,}$|^[A-Z]+\d+-[A-Z]+\d+$/u.test(value.trim())
    ? t('Other detail', 'Outro detalhe') : value
}

function branch(edge) {
  const {relation, source, target} = edge
  const value = relation === 'SECTION' ? source : relation === 'ON_PAGE'
    ? target.replace(/^(Page|Página)\s+/iu, '') : target
  return h('li', {'data-step': 'graph'},
    h('span', {class: 'branch-label'}, caption(relation)),
    h('strong', {}, display(value)))
}

// Equal-height rows keep the ends of these decorative lines inside their labels,
// even when a translation wraps. The named group also works without the SVG.
function star(edges, title, section, machine) {
  const drawing = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  drawing.setAttribute('aria-hidden', 'true')
  const half = Math.ceil(edges.length / 2)
  function side(rows, x) {
    rows.forEach((_, i) => {
      const line = document.createElementNS(drawing.namespaceURI, 'line')
      line.setAttribute('x1', '50%')
      line.setAttribute('y1', '50%')
      line.setAttribute('x2', x)
      line.setAttribute('y2', (i + .5) * 100 / rows.length + '%')
      drawing.append(line)
    })
    return h('ul', {}, rows.map(branch))
  }
  const hub = h('strong', {class: 'hub', 'data-step': section ? 'sections' : null}, title)
  const node = h('div', {class: 'star', role: 'group', 'aria-label': title},
    drawing, side(edges.slice(0, half), '18%'), hub, side(edges.slice(half), '82%'))
  const model = edges.findIndex(e => e.relation === 'SECTION' && e.source === machine)
  if (model >= 0) node.querySelectorAll('li strong')[model].dataset.step = 'machine'
  return node
}

export function sourceMap(path, items) {
  const groups = new Map()
  for (const edge of path.edges) {
    const center = edge.relation === 'SECTION' ? edge.target : edge.source
    const key = JSON.stringify([edge.section, center])
    if (!groups.has(key)) groups.set(key, {center, edges: []})
    groups.get(key).edges.push(edge)
  }
  return Array.from(groups.values(), ({center, edges}) => {
    const {section, relation} = edges[0]
    if (edges.length === 1 && relation === 'CITES') {
      return h('div', {class: 'citation', 'data-step': 'graph'},
        h('strong', {}, reportDates(display(center))), h('span', {}, t('cites', 'cita')),
        h('strong', {}, display(edges[0].target)))
    }
    const index = items.findIndex(item => item.section_id === section && item.title === center)
    const matched = path.sections.some(s => s.id === section && s.title === center)
    const label = index < 0 ? display(center)
      : t('Card', 'Ficha') + (items.length > 1 ? ' ' + (index + 1) : '')
    return star(edges, label, matched, path.machine.model)
  })
}
