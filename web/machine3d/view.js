// Draws the machine and keeps one marker button over each part. It never draws a value.
// px210-real.glb is the detailed model; px210.glb is the plain grey reserve.
// A frame is drawn only when something changes.
import * as THREE from 'three'
import { GLTFLoader } from './vendor/examples/jsm/loaders/GLTFLoader.js'
import { OrbitControls } from './vendor/examples/jsm/controls/OrbitControls.js'
import { h, translate } from '../base.js'

const AZIMUTH = THREE.MathUtils.degToRad(20)
const ELEVATION = THREE.MathUtils.degToRad(22)
// Height kept free above and below the machine for the 44 px markers.
const BAND = 50
const SVG = 'http://www.w3.org/2000/svg'
const MODELS = ['px210-real.glb', 'px210.glb']
const POLAR = [THREE.MathUtils.degToRad(55), THREE.MathUtils.degToRad(80)]
const ZOOM_MS = 420

// The first model that loads and has every part and marker.
async function load(keys) {
  let failure
  for (const file of MODELS) {
    try {
      const { scene } = await new GLTFLoader().loadAsync(file)
      if (keys.every(key => scene.getObjectByName(key) && scene.getObjectByName('marker-' + key)))
        return { machine: scene, file }
      throw new Error(file + ' does not match the parts map')
    } catch (error) {
      failure = error
    }
  }
  throw failure
}

// A small photo studio built in code, so reflective materials have something to reflect.
function studio(renderer) {
  const room = new THREE.Scene()
  room.add(new THREE.Mesh(new THREE.BoxGeometry(20, 12, 20),
    new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(0.14), side: THREE.BackSide })))
  const lamp = (width, height, x, y, z, power) => {
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(width, height),
      new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(power), side: THREE.DoubleSide }))
    panel.position.set(x, y, z)
    panel.lookAt(0, 0, 0)
    room.add(panel)
  }
  lamp(8, 8, 0, 5.9, 0, 8)
  lamp(5, 4, -8, 2, 6, 0.7)
  lamp(3, 6, 9, 1, -3, 0.35)
  const generator = new THREE.PMREMGenerator(renderer)
  const { texture } = generator.fromScene(room, 0.04)
  generator.dispose()
  room.traverse(child => { child.geometry?.dispose(); child.material?.dispose() })
  return texture
}

// A floor under the machine: one shadow map, computed once, and a soft contact patch.
function floor(box, sun) {
  const size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3())
  const reach = Math.max(size.x, size.z)
  const plane = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2)
  const cast = new THREE.Mesh(plane, new THREE.ShadowMaterial({ opacity: 0.42 }))
  cast.scale.set(reach * 2, 1, reach * 2)
  cast.position.set(centre.x, box.min.y, centre.z)
  cast.receiveShadow = true

  const patch = document.createElement('canvas')
  patch.width = patch.height = 128
  const paint = patch.getContext('2d')
  const fade = paint.createRadialGradient(64, 64, 0, 64, 64, 64)
  fade.addColorStop(0, 'rgba(0,0,0,.34)')
  fade.addColorStop(0.6, 'rgba(0,0,0,.18)')
  fade.addColorStop(1, 'rgba(0,0,0,0)')
  paint.fillStyle = fade
  paint.fillRect(0, 0, 128, 128)
  const contact = new THREE.Mesh(plane, new THREE.MeshBasicMaterial({
    map: new THREE.CanvasTexture(patch), transparent: true, depthWrite: false }))
  contact.scale.set(size.x * 1.15, 1, size.z * 1.4)
  contact.position.set(centre.x, box.min.y + 0.005, centre.z)

  sun.position.copy(centre).add(new THREE.Vector3(0.4, 1, 0.6).multiplyScalar(reach * 1.5))
  sun.target.position.copy(centre)
  sun.castShadow = true
  sun.shadow.mapSize.set(1024, 1024)
  sun.shadow.radius = 4
  sun.shadow.normalBias = 0.02
  Object.assign(sun.shadow.camera,
    { left: -reach, right: reach, top: reach, bottom: -reach, near: 0.1, far: reach * 4 })
  sun.shadow.camera.updateProjectionMatrix()
  return [cast, contact]
}

export async function open(stage, keys, select) {
  const started = performance.now()
  const { machine, file } = await load(keys)
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  // Capped: a dense phone screen would otherwise draw several times the pixels.
  renderer.setPixelRatio(Math.min(devicePixelRatio, stage.clientWidth < 500 ? 1.5 : 2))
  renderer.toneMapping = THREE.NeutralToneMapping
  renderer.shadowMap.enabled = true
  renderer.shadowMap.autoUpdate = false
  renderer.shadowMap.needsUpdate = true
  const canvas = renderer.domElement
  stage.prepend(canvas)

  const scene = new THREE.Scene()
  scene.environment = studio(renderer)
  scene.environmentIntensity = 0.62
  const sun = new THREE.DirectionalLight(0xfff4e0, 3.1)
  machine.traverse(child => { if (child.isMesh) child.castShadow = child.receiveShadow = true })
  machine.updateMatrixWorld(true)
  const bounds = new THREE.Box3().setFromObject(machine)
  const ground = floor(bounds, sun)
  scene.add(sun, sun.target, machine, ...ground)

  const sphere = bounds.getBoundingSphere(new THREE.Sphere())
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 200)
  camera.position.setFromSphericalCoords(1, Math.PI / 2 - ELEVATION, AZIMUTH).add(sphere.center)

  // Turn only: the wheel and one-finger vertical drags still scroll the page.
  const controls = new OrbitControls(camera, canvas)
  controls.target.copy(sphere.center)
  controls.enableZoom = controls.enablePan = false
  ;[controls.minPolarAngle, controls.maxPolarAngle] = POLAR
  canvas.style.touchAction = 'pan-y'

  const parts = keys.map((key, i) => ({
    key,
    id: i + 1,
    mesh: machine.getObjectByName(key),
    shell: machine.getObjectByName('shell-' + key),
    marker: machine.getObjectByName('marker-' + key),
    button: stage.querySelector(`button[data-key="${key}"]`)
  }))

  // The part a mesh belongs to, its own shell included.
  function partOf(object) {
    for (; object; object = object.parent) {
      const name = object.name.replace(/^shell-/, '')
      if (keys.includes(name)) return name
    }
    return null
  }

  // Extreme vertices in many directions: the outline to fit, whatever the model's size.
  const directions = Array.from({ length: 160 }, (_, i) => {
    const y = 1 - (i + 0.5) / 80, turn = i * 2.39996
    return new THREE.Vector3(Math.cos(turn) * Math.sqrt(1 - y * y), y, Math.sin(turn) * Math.sqrt(1 - y * y))
  })
  const extremes = directions.map(() => ({ far: -Infinity, point: new THREE.Vector3() }))
  const vertex = new THREE.Vector3()
  machine.traverse(child => {
    if (!child.isMesh) return
    const position = child.geometry.getAttribute('position')
    for (let i = 0; i < position.count; i++) {
      vertex.fromBufferAttribute(position, i).applyMatrix4(child.matrixWorld).sub(sphere.center)
      for (let d = 0; d < directions.length; d++) {
        const reach = vertex.dot(directions[d])
        if (reach > extremes[d].far) {
          extremes[d].far = reach
          extremes[d].point.copy(vertex)
        }
      }
    }
  })

  const DOT_RADIUS = 3.5
  const lines = document.createElementNS(SVG, 'svg')
  canvas.after(lines)
  for (const part of parts) {
    part.leader = document.createElementNS(SVG, 'g')
    part.leader.dataset.key = part.key
    part.line = document.createElementNS(SVG, 'line')
    part.dot = document.createElementNS(SVG, 'circle')
    part.dot.setAttribute('r', String(DOT_RADIUS))
    part.leader.append(part.line, part.dot)
    lines.append(part.leader)
  }

  // Back to the whole machine after a part was approached.
  const back = h('button', { type: 'button', class: 'whole', hidden: '', 'data-pt': 'Máquina inteira' },
    'Whole machine')
  stage.after(back)
  translate()

  // Distance and frame shift that make the outline fill the frame at this turn:
  // 90% of a narrow one, 75% of a wide one, and never into the marker bands.
  function whole(direction, width, height) {
    const right = new THREE.Vector3(0, 1, 0).cross(direction).normalize()
    const up = direction.clone().cross(right)
    const focal = height / 2 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))
    const boxWidth = width * (width < 500 ? 0.9 : 0.75), boxHeight = height - 2 * BAND
    const flat = extremes.map(({ point: v }) => [v.dot(right), v.dot(up), v.dot(direction)])
    let distance = sphere.radius * 4, left, rightEdge, bottom, top
    for (let pass = 0; pass < 6; pass++) {
      left = bottom = Infinity
      rightEdge = top = -Infinity
      for (const [x, y, z] of flat) {
        const scale = focal / (distance - z)
        left = Math.min(left, x * scale)
        rightEdge = Math.max(rightEdge, x * scale)
        bottom = Math.min(bottom, y * scale)
        top = Math.max(top, y * scale)
      }
      if (pass < 5) distance *= Math.max((rightEdge - left) / boxWidth, (top - bottom) / boxHeight)
    }
    // Read by the browser test: the outline in stage pixels.
    stage.dataset.outline = [width / 2 - (rightEdge - left) / 2, height / 2 - (top - bottom) / 2,
      rightEdge - left, top - bottom].map(Math.round).join(' ')
    return { distance, x: (left + rightEdge) / 2, y: -(bottom + top) / 2 }
  }

  // Far enough to keep a neighbour of the part in the frame.
  function closest(radius, width, height) {
    const half = THREE.MathUtils.degToRad(camera.fov / 2)
    const narrowest = Math.min(half, Math.atan(Math.tan(half) * width / height))
    return Math.max(radius / Math.sin(narrowest) * 1.6, sphere.radius * 0.5)
  }

  // zoom runs from 0 (whole machine) to 1 (the approached part).
  let zoom = 0, near = null, tween = 0

  function frame(width, height) {
    const direction = camera.position.clone().sub(controls.target).normalize()
    const far = whole(direction, width, height)
    controls.target.copy(sphere.center)
    let { distance, x, y } = far
    if (near && zoom > 0) {
      const close = Math.min(far.distance, closest(near.radius, width, height))
      controls.target.lerp(near.center, zoom)
      distance += (close - distance) * zoom
      x *= 1 - zoom
      y *= 1 - zoom
    }
    camera.position.copy(direction).multiplyScalar(distance).add(controls.target)
    camera.lookAt(controls.target)
    camera.setViewOffset(width, height, x, y, width, height)
    camera.updateMatrixWorld()
  }

  // Markers sit in a row above and a row below the machine, so none covers a part
  // or another marker; a thin line ends on the part itself.
  function spread(row, width) {
    row.sort((a, b) => a.x - b.x)
    let edge = -Infinity
    for (const item of row) edge = item.label = Math.max(item.x, edge + 46, 24)
    edge = Infinity
    for (let i = row.length - 1; i >= 0; i--) edge = row[i].label = Math.min(row[i].label, edge - 46, width - 24)
  }

  // Which part each pixel shows: one flat render, so the cost does not grow with the parts.
  const picture = new THREE.WebGLRenderTarget(1, 1)
  const flats = keys.map((_, i) => new THREE.MeshBasicMaterial({
    color: new THREE.Color().setRGB((i + 1) / 255, 0, 0), toneMapped: false, side: THREE.DoubleSide }))
  const blank = new THREE.MeshBasicMaterial({ color: 0, toneMapped: false, side: THREE.DoubleSide })
  let pixels = new Uint8Array(4)

  // One flat picture of which part is in front at each pixel.
  function flat(w, h, alone) {
    picture.setSize(w, h)
    if (pixels.length !== w * h * 4) pixels = new Uint8Array(w * h * 4)
    const kept = []
    machine.traverse(child => {
      if (child.isLineSegments) { kept.push([child, null, child.visible]); child.visible = false }
      if (!child.isMesh) return
      kept.push([child, child.material, child.visible])
      const key = partOf(child)
      child.material = key ? flats[keys.indexOf(key)] : blank
      // A surface seen through no longer hides anything.
      if (child.userData.open || (alone && key !== alone)) child.visible = false
    })
    for (const mesh of ground) mesh.visible = false
    const colour = renderer.getClearColor(new THREE.Color()), alpha = renderer.getClearAlpha()
    renderer.setClearColor(0, 1)
    renderer.setRenderTarget(picture)
    renderer.render(scene, camera)
    renderer.readRenderTargetPixels(picture, 0, 0, w, h, pixels)
    renderer.setRenderTarget(null)
    renderer.setClearColor(colour, alpha)
    for (const [child, material, visible] of kept) {
      if (material) child.material = material
      child.visible = visible
    }
    for (const mesh of ground) mesh.visible = true
  }

  function look(width, height) {
    const w = Math.ceil(width), h = Math.ceil(height)
    flat(w, h)

    // The pixel of this part closest to its marker, away from the part's edge when possible.
    const at = (x, y) => x < 0 || y < 0 || x >= w || y >= h ? 0 : pixels[((h - 1 - y) * w + x) * 4]
    const best = parts.map(() => [null, null])
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const id = at(x, y)
        if (!id || id > parts.length) continue
        const part = parts[id - 1]
        const far = (x + 0.5 - part.x) ** 2 + (y + 0.5 - part.y) ** 2
        const [inside, edge] = best[id - 1]
        if (inside && far >= inside.far) continue
        const deep = at(x - 2, y) === id && at(x + 2, y) === id && at(x, y - 2) === id && at(x, y + 2) === id
        if (deep || !edge || far < edge.far) best[id - 1][deep ? 0 : 1] = { x: x + 0.5, y: y + 0.5, far }
      }
    }
    return best.map(([inside, edge]) => inside ?? edge)
  }

  const point = new THREE.Vector3()
  let frames = 0

  function draw() {
    const { clientWidth: width, clientHeight: height } = stage
    if (!width || !height) return
    frame(width, height)
    renderer.render(scene, camera)
    stage.dataset.frames = ++frames
    stage.dataset.view = zoom > 0 ? 'part' : 'whole'
    back.hidden = !(near && zoom > 0)
    // Markers belong to the whole view; up close the chosen part speaks for itself.
    // While the machine is being dragged they are hidden, and placed again on release.
    if (zoom === 0 && !turning) place(width, height)
  }

  function place(width, height) {
    for (const part of parts) {
      part.marker.getWorldPosition(point).project(camera)
      part.rank = point.y
      part.x = (point.x + 1) / 2 * width
      part.y = (1 - point.y) / 2 * height
    }
    look(width, height).forEach((seen, i) => {
      parts[i].behind = !seen
      if (seen) Object.assign(parts[i], { x: seen.x, y: seen.y })
    })
    const byHeight = [...parts].sort((a, b) => b.rank - a.rank)
    const half = Math.ceil(byHeight.length / 2)
    for (const [row, y] of [[byHeight.slice(0, half), 24], [byHeight.slice(half), height - 24]]) {
      spread(row, width)
      for (const { x, y: anchor, label, behind, button, leader, line, dot } of row) {
        button.style.transform = `translate(${label}px, ${y}px)`
        button.classList.toggle('behind', behind)
        leader.classList.toggle('behind', behind)
        for (const [name, value] of [['x1', label], ['y1', y < anchor ? y + 13 : y - 13], ['x2', x], ['y2', anchor]])
          line.setAttribute(name, value)
        dot.setAttribute('cx', x)
        dot.setAttribute('cy', anchor)
      }
    }
  }

  let turning = false

  // One draw per screen refresh, however many changes arrive.
  let queued = 0
  function redraw() {
    queued ||= requestAnimationFrame(() => { queued = 0; draw() })
  }

  // A surface seen through, or solid again.
  function see(mesh, through) {
    const { material } = mesh, plain = mesh.userData.plain
    mesh.userData.open = through
    material.transparent = through || plain.transparent
    material.opacity = through ? 0.12 : plain.opacity
    material.depthWrite = through ? false : plain.depthWrite
    material.needsUpdate = true
  }

  // Picks the side from which most of the part shows, then sees through what is still
  // in front of it. Returns the turn and the height of the close-up.
  function frameUp(part, center, radius, start) {
    const { clientWidth: width, clientHeight: height } = stage
    const w = 200, h = Math.max(1, Math.round(200 * height / width))
    const distance = closest(radius, width, height)
    const pose = (azimuth, polar) => {
      camera.position.setFromSphericalCoords(distance, polar, azimuth).add(center)
      camera.lookAt(center)
      camera.clearViewOffset()
      camera.updateMatrixWorld()
    }
    const count = () => {
      let found = 0
      for (let i = 0; i < w * h; i++) if (pixels[i * 4] === part.id) found++
      return found
    }
    const kept = camera.position.clone()
    let best
    for (const offset of [0, 40, -40, 80, -80, 130, -130, 180]) {
      for (const elevation of [22, 34]) {
        const azimuth = start + THREE.MathUtils.degToRad(offset)
        const polar = Math.PI / 2 - THREE.MathUtils.degToRad(elevation)
        pose(azimuth, polar)
        flat(w, h)
        // A small preference for the marker side when two views show about the same.
        const score = count() * (1 - Math.abs(offset) / 900)
        if (!best || score > best.score) best = { score, azimuth, polar }
      }
    }
    pose(best.azimuth, best.polar)
    flat(w, h, part.key)
    const shape = []
    for (let i = 0; i < w * h; i++) if (pixels[i * 4] === part.id) shape.push(i)
    // Whatever stands between the reader and the part is seen through.
    for (let n = 0; n < 24 && shape.length; n++) {
      const i = shape[Math.floor((n + 0.5) * shape.length / 24)]
      sight.setFromCamera(new THREE.Vector2((i % w + 0.5) / w * 2 - 1, (Math.floor(i / w) + 0.5) / h * 2 - 1), camera)
      for (const { object } of sight.intersectObject(machine, true)) {
        if (partOf(object) === part.key && !object.userData.open) break
        if (object.isMesh && partOf(object) !== part.key && !object.userData.open) {
          see(object, true)
          through.push(object)
        }
      }
    }
    camera.position.copy(kept)
    camera.lookAt(controls.target)
    return best
  }
  const sight = new THREE.Raycaster()
  let through = []

  const calm = matchMedia('(prefers-reduced-motion: reduce)')

  // Moves to a part, or back to the whole machine.
  function approach(part) {
    cancelAnimationFrame(tween)
    for (const mesh of through) see(mesh, false)
    through = []
    if (!part && !near) return draw()
    const from = zoom, to = part ? 1 : 0
    const spherical = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target))
    const azimuth = spherical.theta, polar = spherical.phi
    let turn = 0, rise = 0
    if (part) {
      const box = new THREE.Box3().setFromObject(part.mesh)
      const next = box.getBoundingSphere(new THREE.Sphere())
      const [x, , z] = part.marker.userData.normal ?? [0, 0, 0]
      const chosen = frameUp(part, next.center, next.radius,
        Math.hypot(x, z) > 0.3 ? Math.atan2(x, z) : azimuth)
      turn = THREE.MathUtils.euclideanModulo(chosen.azimuth - azimuth + Math.PI, 2 * Math.PI) - Math.PI
      rise = chosen.polar - polar
      // Between two parts the camera leaves from where it is.
      if (near && zoom > 0) next.from = { center: near.center.clone(), radius: near.radius }
      near = next
    }
    const goal = part && { center: near.center.clone(), radius: near.radius }
    const origin = part && near.from
    const started = performance.now()
    const step = now => {
      const done = calm.matches ? 1 : Math.min(1, Math.max(0, now - started) / ZOOM_MS)
      const eased = done * done * (3 - 2 * done)
      zoom = from + (to - from) * eased
      if (origin) {
        near.center.lerpVectors(origin.center, goal.center, eased)
        near.radius = origin.radius + (goal.radius - origin.radius) * eased
      }
      spherical.theta = azimuth + turn * eased
      spherical.phi = polar + rise * eased
      camera.position.setFromSpherical(spherical).add(controls.target)
      draw()
      if (done < 1) tween = requestAnimationFrame(step)
      else if (!part) near = null
    }
    step(started)
  }
  back.addEventListener('click', () => {
    clearTimeout(waiting)
    const chosen = parts.find(part => part.button.getAttribute('aria-pressed') === 'true')
    approach(null)
    // The button is about to disappear, so focus goes back to the part in the list.
    document.querySelector(`#parts [data-key="${chosen?.key}"]`)?.focus({ preventScroll: true })
    if (document.activeElement === document.body) document.querySelector('#picker > summary')?.focus()
  })

  function resize() {
    const { clientWidth: width, clientHeight: height } = stage
    if (!width || !height) { back.hidden = true; return }
    renderer.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    draw()
  }

  // A click on the mesh selects the part; a drag only turns the machine.
  const ray = new THREE.Raycaster()
  let down = null
  canvas.addEventListener('pointerdown', event => { down = [event.clientX, event.clientY] })
  canvas.addEventListener('pointermove', event => {
    if (turning || !down || !event.buttons) return
    if (Math.hypot(event.clientX - down[0], event.clientY - down[1]) <= 6) return
    turning = true
    stage.dataset.turning = 'true'
  })
  function released() {
    if (!turning) return
    turning = false
    delete stage.dataset.turning
    draw()
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) window.addEventListener(type, released)
  canvas.addEventListener('pointerup', event => {
    if (!down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 6) return
    const box = canvas.getBoundingClientRect()
    // A leader dot identifies its own part even when another mesh covers it.
    // Use the closest dot within the painted radius, then fall back to the mesh.
    if (zoom === 0 && !turning) {
      const x = event.clientX - box.left, y = event.clientY - box.top
      let target = null, distance = DOT_RADIUS
      for (const part of parts) {
        const d = Math.hypot(x - part.x, y - part.y)
        if (d <= distance) { target = part; distance = d }
      }
      if (target) return select(target.key)
    }
    ray.setFromCamera(new THREE.Vector2(
      (event.clientX - box.left) / box.width * 2 - 1,
      1 - (event.clientY - box.top) / box.height * 2), camera)
    // The nearest surface counts, looking through a shell that is open.
    const hit = ray.intersectObject(machine, true).find(found => !found.object.userData.open)
    const key = hit && partOf(hit.object)
    if (key) select(key)
  })
  canvas.addEventListener('webglcontextlost', () => { stage.hidden = true; back.hidden = true })

  controls.addEventListener('change', redraw)
  new ResizeObserver(resize).observe(stage)
  resize()
  stage.dataset.model = file
  stage.dataset.load = Math.round(performance.now() - started)

  // Materials are copied per mesh, so changing one part never changes another.
  const amber = new THREE.Color(getComputedStyle(stage).getPropertyValue('--accent').trim())
  const outline = new THREE.LineBasicMaterial({ color: amber, toneMapped: false })
  function meshes(root) {
    const found = []
    root?.traverse(child => { if (child.isMesh) found.push(child) })
    return found
  }
  for (const mesh of meshes(machine)) {
    mesh.material = mesh.material.clone()
    const { emissive, emissiveIntensity, transparent, opacity, depthWrite } = mesh.material
    mesh.userData.plain = { emissive: emissive?.clone(), emissiveIntensity, transparent, opacity, depthWrite }
  }
  for (const part of parts) {
    part.meshes = meshes(part.mesh)
    part.covers = meshes(part.shell)
  }

  let chosen = null, waiting = 0
  // Named apart from window.focus. Opening does not call it.
  function focusPart(key) {
    clearTimeout(waiting)
    waiting = setTimeout(() => approach(parts.find(part => part.key === key)), 30)
  }
  stage.dataset.ready = 'true'
  return {
    // A faint glow and an edge line: the part keeps its own material.
    highlight(selected) {
      for (const part of parts) {
        const on = part.key === selected
        part.leader.classList.toggle('chosen', on)
        for (const mesh of part.meshes) {
          const { material, userData: { plain } } = mesh
          if (material.emissive) {
            material.emissive.copy(on ? amber : plain.emissive)
            material.emissiveIntensity = on ? 0.16 : plain.emissiveIntensity
          }
          if (on && !mesh.userData.edges) {
            const edges = mesh.userData.edges = new THREE.LineSegments(
              new THREE.EdgesGeometry(mesh.geometry, 30), outline)
            edges.raycast = () => {}
            mesh.add(edges)
          }
          if (mesh.userData.edges) mesh.userData.edges.visible = on
        }
        for (const mesh of part.covers) see(mesh, on)
      }
      // Painted body hides the inner parts. Open it only for those four.
      const inside = selected === 'swing-motor-seal' || selected === 'slew-bearing' ||
        selected === 'brake-disc' || selected === 'injector'
      machine.traverse(child => {
        if (child.isMesh && (child.name === 'body-paint' || child.name === 'body-graphite')) see(child, inside)
      })
      const changed = chosen !== selected
      chosen = selected
      if (changed) clearTimeout(waiting)
      if (changed && !selected) approach(null)
      else draw()
    },
    // Lets the list and the panel answer the click before the close-up is worked out.
    focus: focusPart
  }
}
