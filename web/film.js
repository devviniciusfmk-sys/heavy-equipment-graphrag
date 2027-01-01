const video = document.querySelector("#film-video");
const sound = document.querySelector("#film-sound");
const small = matchMedia("(max-width: 820px)").matches;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches || navigator.connection?.saveData;

// The source is set here so a phone never downloads the large file.
const load = () => { if (!video.src) video.src = small ? "film-en-480p.mp4" : "film-en-720p.mp4"; };

if (!calm) {
  new IntersectionObserver(([entry]) => {
    if (!video.muted) return;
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
