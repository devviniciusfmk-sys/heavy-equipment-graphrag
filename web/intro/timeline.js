// Seconds per scene. All other positions use progress within one scene, from 0 to 1.
export const durations = [8, 7, 4, 4, 6, 4, 5]
export const starts = durations.map((_, i) => durations.slice(0, i).reduce((a, b) => a + b, 0))
export const total = starts.at(-1) + durations.at(-1)
export const cue = Object.freeze({ first: .2, manual: .54, swap: .16, bulletin: .385, landing: .64 })
const links = [.415, .56, .705, .85]

// Rebuild the text only on a change of evidence, never on every camera frame.
export function phase(scene, progress) {
  switch (scene) {
    case 1: return Number(progress >= cue.first)
    case 2: return links.filter(at => progress >= at).length
    case 4: return Number(progress >= cue.manual)
    case 5: return Number(progress >= cue.swap) + Number(progress >= cue.bulletin)
    default: return 0
  }
}
