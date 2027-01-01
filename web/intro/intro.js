import { getJSON, page, t } from '../base.js'
import { prepare } from './recordings.js'
import { createPanel } from './panel.js'
import { durations, starts, total, phase } from './timeline.js'

function bindHint(root, bar) {
  const hint = root.querySelector('#intro-hint')
  const mobile = matchMedia('(max-width: 840px)')
  function firstVisit() {
    if (!mobile.matches) return
    try {
      hint.hidden = localStorage.getItem('graph-step-hint') === 'seen'
      localStorage.setItem('graph-step-hint', 'seen')
    } catch { /* A private window may block storage. */ }
  }
  firstVisit()
  mobile.addEventListener('change', firstVisit)
  bar.addEventListener('pointerdown', event => {
    if (!mobile.matches) return
    event.target.setPointerCapture(event.pointerId)
    bar.classList.add('show-names')
    hint.style.visibility = 'hidden'
  })
  bar.addEventListener('lostpointercapture', () => bar.classList.remove('show-names'))
}

function still(scene, lang) {
  const suffix = scene === 1 || scene === 6 ? '' : '-' + lang
  return new URL('./stills/' + scene + suffix + '.webp', import.meta.url).href
}

async function mount(root, film) {
  const stage = root.querySelector('#intro-stage')
  const stageToggle = root.querySelector('#intro-stage-toggle')
  const poster = stage.querySelector('img')
  const play = root.querySelector('#intro-play')
  const bar = root.querySelector('#intro-steps')
  const motion = matchMedia('(prefers-reduced-motion: reduce)')
  const [recorded, extra] = await Promise.all([
    getJSON(new URL('../data/recorded.json', import.meta.url)),
    getJSON(new URL('../data/scenes.json', import.meta.url))
  ])
  const data = prepare(recorded, extra)
  const renderPanel = createPanel(root, data)
  let scene = 1, progress = 1, lastPanel
  let draw, frame, started, playing = false, wantsPlayback = true
  let visible = false
  const panel = root.querySelector('#intro-panel')

  function label() {
    stageToggle.hidden = !draw
    stageToggle.setAttribute('aria-pressed', String(playing))
    stageToggle.ariaLabel = playing
      ? t('Pause the 3D scene', 'Pausar a cena 3D')
      : t('Play the 3D scene', 'Tocar a cena 3D')
    if (draw) {
      play.textContent = playing ? t('Pause', 'Pausar') : t('Play', 'Iniciar')
      play.setAttribute('aria-pressed', String(playing))
    } else {
      play.textContent = scene === 7 ? t('Restart', 'Reiniciar') : t('Next', 'Próxima')
      play.removeAttribute('aria-pressed')
    }
    panel.setAttribute('aria-live', playing ? 'off' : 'polite')
  }

  function show(number, fraction) {
    scene = number
    progress = fraction
    const step = phase(scene, progress)
    const key = [page.lang, scene, step].join('/')
    if (lastPanel !== key) {
      lastPanel = key
      root.dataset.scene = String(scene)
      renderPanel(scene, step)
      label()
    }
    if (draw) {
      if (visible && !document.hidden) draw(scene, progress, page.lang)
    } else {
      const url = still(scene, page.lang)
      if (poster.src !== url) {
        // Never carry an old torque illustration into another serial or the refusal.
        poster.hidden = true
        poster.src = url
        poster.decode().then(() => {
          if (!draw && poster.src === url) poster.hidden = false
        }).catch(() => {})
      }
    }
  }

  // The film can suspend playback without clearing a manual pause.
  function syncPlayback() {
    const run = wantsPlayback && !film.playing && !!draw
    if (playing === run) return
    playing = run
    if (playing) resume()
    else cancelAnimationFrame(frame)
    label()
  }

  function pause() {
    wantsPlayback = false
    syncPlayback()
  }

  function useStills() {
    draw = null
    syncPlayback()
    stage.querySelector('canvas')?.remove()
    root.dataset.mode = 'still'
    poster.hidden = false
    show(scene, 1)
    label()
    root.dataset.ready = 'true'
  }

  function tick(now) {
    if (!playing || !visible || document.hidden) return
    // play() changes paused synchronously, before the browser delivers its play event.
    if (film.playing) return syncPlayback()
    if (motion.matches) return useStills()
    const elapsed = Math.max(0, (now - started) / 1000)
    if (elapsed >= total) {
      pause()
      show(7, 1)
      return
    }
    const index = starts.findLastIndex(at => at <= elapsed)
    show(index + 1, (elapsed - starts[index]) / durations[index])
    if (playing) frame = requestAnimationFrame(tick)
  }

  function resume() {
    const elapsed = starts[scene - 1] + durations[scene - 1] * progress
    started = performance.now() - (elapsed >= total ? 0 : elapsed * 1000)
    cancelAnimationFrame(frame)
    if (visible && !document.hidden) frame = requestAnimationFrame(tick)
  }

  function start(number) {
    film.stop()
    if (number) show(number, draw ? 0 : 1)
    wantsPlayback = true
    if (playing) resume()
    else syncPlayback()
  }

  function toggle() {
    if (!draw) return start(scene % 7 + 1)
    if (playing) pause()
    else start()
  }

  play.addEventListener('click', toggle)
  stageToggle.addEventListener('click', toggle)
  stage.addEventListener('click', event => {
    if (event.target === stage && draw && !playing) start()
  })
  film.onChange = syncPlayback
  bar.addEventListener('click', event => {
    const button = event.target.closest('[data-jump]')
    if (button) start(Number(button.dataset.jump))
  })
  root.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
    let target
    if (/^[1-7]$/.test(event.key)) target = Number(event.key)
    if (event.key === 'ArrowRight') target = Math.min(7, scene + 1)
    if (event.key === 'ArrowLeft') target = Math.max(1, scene - 1)
    if (!target) return
    event.preventDefault()
    start(target)
    bar.children[target - 1].focus({ preventScroll: true })
  })
  root.querySelector('#intro-ask').addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
    pause()
    // Keep the native #query destination, then focus its text area without a second scroll.
    requestAnimationFrame(() => document.querySelector('#query #question')?.focus({ preventScroll: true }))
  })
  new MutationObserver(() => {
    show(scene, progress)
    label()
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] })
  bindHint(root, bar)
  root.querySelector('.intro-controls').hidden = false
  // Reserve the result area, without flashing the answer before playback starts.
  show(1, 0)

  function visibility() {
    cancelAnimationFrame(frame)
    if (!visible || document.hidden) return
    if (playing) resume()
    else show(scene, progress)
  }
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting
    visibility()
  }).observe(stage)
  document.addEventListener('visibilitychange', visibility)
  new ResizeObserver(() => {
    if (draw && !playing) show(scene, progress)
  }).observe(stage)

  // Keep the loaded poster and all controls usable while fetching the optional renderer.
  if (motion.matches || navigator.connection?.saveData || navigator.deviceMemory <= 2) return useStills()
  const canvas = document.createElement('canvas')
  canvas.setAttribute('aria-hidden', 'true')
  let context
  try {
    context = canvas.getContext('webgl2', { alpha: true, antialias: true })
  } catch { return useStills() }
  if (!context) return useStills()
  let cancelled = false
  function stopRendering() {
    cancelled = true
    useStills()
  }
  motion.addEventListener('change', () => { if (motion.matches) stopRendering() })
  canvas.addEventListener('webglcontextlost', stopRendering)
  try {
    await poster.decode().catch(() => {})
    if (cancelled) return
    const renderer = await import('./scene.js')
    if (cancelled) return
    await renderer.initialize(stage, data, context)
    if (cancelled || motion.matches || context.isContextLost()) return useStills()
    draw = renderer.draw
    stage.append(canvas)
    root.dataset.mode = 'webgl'
    poster.hidden = true
    show(scene, 0)
    label()
    syncPlayback()
    root.dataset.ready = 'true'
  } catch {
    useStills()
  }
}

export function startIntro(intro, film) {
  mount(intro, film).catch(() => {
    intro.dataset.ready = 'error'
    intro.querySelector('.intro-controls').hidden = true
    intro.querySelector('#intro-sheet').textContent = t(
      'The recorded presentation is unavailable.', 'A apresentação gravada está indisponível.')
  })
}
