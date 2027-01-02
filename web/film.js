const video = document.querySelector("#film-video");
const sound = document.querySelector("#film-sound");
const small = matchMedia("(max-width: 820px)").matches;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches || navigator.connection?.saveData;

// The source is set here so a phone never downloads the large file.
const load = () => { if (!video.src) video.src = small ? "film-en-480p.mp4" : "film-en-720p.mp4"; };

// Autoplay lasts longer than five seconds, so the reader needs a way to stop it (WCAG 2.2.2).
const toggle = document.createElement("button");
toggle.type = "button";
toggle.id = "film-toggle";
video.after(toggle);
// A scroll pause may hand playback to 3D. A manual pause must hold both players.
let pauseReason = calm ? "manual" : null;
const label = () => {
  toggle.dataset.state = video.paused ? "paused" : "playing";
  toggle.ariaLabel = video.paused ? "Play the film without sound" : "Pause the film";
};
video.addEventListener("play", () => {
  if (!video.paused) pauseReason = null;
  label();
});
video.addEventListener("pause", () => {
  // Native controls and media keys can pause the video without using our button.
  if (video.paused && !video.ended && !video.error && !pauseReason) pauseReason = "manual";
  label();
});
label();

const film = {
  get blocksScene() {
    return !video.paused || (pauseReason === "manual" && !video.ended);
  },
  stop(reason = "manual") {
    pauseReason = reason;
    video.pause();
  }
};
for (const event of ["play", "pause", "ended"]) {
  video.addEventListener(event, () => film.onChange?.());
}

function playFilm() {
  load();
  pauseReason = null;
  video.play().catch(() => film.onChange?.());
  // Stop the scene in this frame, before the asynchronous play event.
  film.onChange?.();
}

toggle.addEventListener("click", () => video.paused ? playFilm() : film.stop());

if (!calm) {
  new IntersectionObserver(entries => {
    if (!entries.at(-1).isIntersecting) {
      if (!video.paused) film.stop("scroll");
    } else if ((!pauseReason || pauseReason === "scroll") && !video.controls && !video.ended) {
      playFilm();
    }
  }).observe(video);
}

sound.addEventListener("click", () => {
  load();
  video.muted = false;
  video.controls = true;
  video.currentTime = 0;
  playFilm();
  sound.hidden = true;
  toggle.hidden = true;
  video.focus();
});

document.querySelector("#film-try").addEventListener("click", () => {
  film.stop();
  document.querySelector("#question").focus({ preventScroll: true });
  document.querySelector("#query").scrollIntoView({ block: "start" });
});

// Chapter selection preserves the reader's audio choice.
const chapters = document.querySelector("#film-chapters");
const expanded = matchMedia("(min-width: 901px)");
const adaptChapters = () => { chapters.open = expanded.matches; };
adaptChapters();
expanded.addEventListener("change", adaptChapters);

const cues = [...chapters.querySelectorAll("[data-start]")];
for (const cue of cues) {
  const start = Number(cue.dataset.start);
  cue.dataset.clock = new Date(start * 1000).toISOString().slice(14, 19);
  cue.setAttribute("aria-controls", video.id);
  cue.addEventListener("click", () => {
    load();
    video.currentTime = start;
    playFilm();
    if (!expanded.matches) video.scrollIntoView({ block: "nearest" });
  });
}
video.addEventListener("timeupdate", () => {
  const current = cues.findLast(cue => Number(cue.dataset.start) <= video.currentTime);
  if (!current || current.hasAttribute("aria-current")) return;
  chapters.querySelector("[aria-current]")?.removeAttribute("aria-current");
  current.setAttribute("aria-current", "time");
});

// The 3D presentation waits until the reader gets near it. A still image holds its place.
const intro = document.querySelector("#intro");
const wait = new IntersectionObserver(([entry]) => {
  if (!entry.isIntersecting) return;
  wait.disconnect();
  import("./intro/intro.js").then(({ startIntro }) => startIntro(intro, film));
});
wait.observe(small ? intro.querySelector("#intro-stage") : intro);
