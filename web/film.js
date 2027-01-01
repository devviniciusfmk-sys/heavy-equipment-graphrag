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
let stopped = calm;
const label = () => {
  const pt = document.documentElement.lang.startsWith("pt");
  toggle.dataset.state = video.paused ? "paused" : "playing";
  toggle.ariaLabel = video.paused ? (pt ? "Tocar o filme sem som" : "Play the film without sound") : (pt ? "Pausar o filme" : "Pause the film");
};
video.addEventListener("play", label);
video.addEventListener("pause", label);
new MutationObserver(label).observe(document.documentElement, { attributeFilter: ["lang"] });
label();
toggle.addEventListener("click", () => {
  stopped = !video.paused;
  if (stopped) video.pause(); else { load(); video.play().catch(() => {}); }
});

if (!calm) {
  new IntersectionObserver(([entry]) => {
    if (!video.muted || stopped) return;
    if (entry.isIntersecting) { load(); video.play().catch(() => {}); } else video.pause();
  }, { threshold: 0.4 }).observe(video);
}

sound.addEventListener("click", () => {
  load();
  video.muted = false;
  video.controls = true;
  video.currentTime = 0;
  video.play();
  sound.hidden = true;
  toggle.hidden = true;
  video.focus();
});

// The 3D presentation waits until the reader gets near it. A still image holds its place.
const intro = document.querySelector("#intro");
const wait = new IntersectionObserver(([entry]) => {
  if (!entry.isIntersecting) return;
  wait.disconnect();
  import("./intro/intro.js");
}, { rootMargin: small ? "0px 0px -35% 0px" : "0px" });
wait.observe(intro);
