const slides = Array.from(document.querySelectorAll(".slide"));
const prevBtn = document.getElementById("prev-btn");
const nextBtn = document.getElementById("next-btn");
const counter = document.getElementById("slide-counter");

let current = 0;

function show(idx) {
  current = Math.max(0, Math.min(slides.length - 1, idx));
  slides.forEach((s, i) => s.classList.toggle("active", i === current));
  const time = slides[current].dataset.time || "";
  counter.textContent = `Slide ${current + 1} / ${slides.length} · ${time}`;
}

prevBtn.addEventListener("click", () => show(current - 1));
nextBtn.addEventListener("click", () => show(current + 1));

document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight" || e.key === " ") show(current + 1);
  if (e.key === "ArrowLeft") show(current - 1);
  if (["1", "2", "3", "4"].includes(e.key)) show(Number(e.key) - 1);
});

show(0);
