"use strict";

const formatNumber = new Intl.NumberFormat("en-AU", { maximumFractionDigits: 3 });

function readJSON(id) {
  const element = document.getElementById(id);
  return element ? JSON.parse(element.textContent) : null;
}

function tokens(query) {
  return query.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
}

function matches(words, value) {
  const haystack = value.toLocaleLowerCase();
  return words.every(word => haystack.includes(word));
}

function initSearch() {
  const form = document.querySelector("[data-question-search] form");
  if (!form) return;
  const data = readJSON("question-index");
  const field = document.getElementById("question-search");
  const year = document.getElementById("search-year");
  const guides = document.getElementById("search-guides");
  const status = document.getElementById("search-status");
  const list = document.getElementById("search-results");
  const more = document.getElementById("search-more");
  let limit = 8;
  const render = () => {
    const words = tokens(field.value);
    const active = words.length > 0 || year.value || guides.checked;
    list.replaceChildren();
    if (!active) {
      status.textContent = "";
      list.hidden = true;
      more.hidden = true;
      return;
    }
    const results = data.filter(row => {
      const number = row.ref.replace(/^[A-Za-z]+/, "");
      return (!year.value || String(row.year) === year.value) && (!guides.checked || row.guide)
        && matches(words, `${row.subject} ${row.year} ${row.paper} ${row.ref} question ${number} ${row.topic}`);
    });
    for (const row of results.slice(0, limit)) {
      const item = document.createElement("li");
      const anchor = document.createElement("a");
      const topic = document.createElement("strong");
      const context = document.createElement("span");
      const kind = document.createElement("span");
      anchor.href = row.url;
      topic.textContent = row.topic;
      context.textContent = `${row.subject} · ${row.year} · ${row.paper} · ${row.ref}`;
      kind.className = row.guide ? "pill available" : "pill";
      kind.textContent = row.guide ? "Interactive guide" : row.transcribed ? "Read question" : "Paper only";
      anchor.append(topic, context, kind);
      item.append(anchor);
      list.append(item);
    }
    status.textContent = results.length
      ? `${results.length} matching ${results.length === 1 ? "question" : "questions"}`
      : "No questions match those filters.";
    list.hidden = !results.length;
    more.hidden = results.length <= limit;
  };
  function update() {
    limit = 8;
    render();
  }
  form.addEventListener("submit", event => event.preventDefault());
  field.addEventListener("input", update);
  year.addEventListener("change", update);
  guides.addEventListener("change", update);
  more.addEventListener("click", () => {
    limit += 8;
    render();
    if (more.hidden) list.lastElementChild?.querySelector("a")?.focus();
  });
  render();
}

function initGroupFilter() {
  const filter = document.getElementById("group-filter");
  if (!filter) return;
  const cards = document.querySelectorAll(".subject-card");
  filter.addEventListener("change", () => {
    for (const card of cards) card.hidden = Boolean(filter.value && card.dataset.group !== filter.value);
  });
}

function initPaperCopy() {
  const button = document.getElementById("copy-paper");
  if (!button) return;
  const text = readJSON("paper-clipboard-text");
  const status = document.getElementById("copy-paper-status");
  const label = button.textContent;
  let timer;
  let copying = false;
  button.hidden = false;

  button.addEventListener("click", async () => {
    if (copying) return;
    copying = true;
    clearTimeout(timer);
    status.textContent = "";
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied!";
      status.textContent = "Copied!";
      status.classList.add("sr-only");
      timer = setTimeout(() => {
        button.textContent = label;
        status.textContent = "";
      }, 2000);
    } catch {
      button.textContent = label;
      status.classList.remove("sr-only");
      status.textContent = "Clipboard access failed. Allow clipboard access and try again.";
    } finally {
      copying = false;
    }
  });
}

function initPaperFilter() {
  const search = document.getElementById("paper-filter");
  if (!search) return;
  const toggle = document.getElementById("paper-guides");
  const rows = Array.from(document.querySelectorAll("[data-question]"));
  const sections = document.querySelectorAll("[data-question-section]");
  const count = document.getElementById("paper-count");
  const empty = document.getElementById("paper-empty");
  const apply = () => {
    const words = tokens(search.value);
    let total = 0;
    let guideCount = 0;
    for (const row of rows) {
      const guide = row.dataset.guide === "true";
      row.hidden = (toggle.checked && !guide) || !matches(words, row.dataset.query);
      if (!row.hidden) {
        total += 1;
        if (guide) guideCount += 1;
      }
    }
    for (const section of sections) section.hidden = !section.querySelector("tbody tr:not([hidden])");
    count.textContent = `${total} ${total === 1 ? "question" : "questions"} · ${guideCount} ${guideCount === 1 ? "guide" : "guides"}`;
    empty.hidden = total > 0;
  };
  search.addEventListener("input", apply);
  toggle.addEventListener("change", apply);
  apply();
}

function numberFromText(value) {
  const text = value.trim().replaceAll("−", "-");
  const decimal = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/;
  if (decimal.test(text)) return Number(text);
  const fraction = text.split("/").map(part => part.trim());
  if (fraction.length === 2 && fraction.every(part => decimal.test(part)) && Number(fraction[1]) !== 0) {
    return Number(fraction[0]) / Number(fraction[1]);
  }
  return NaN;
}

function feedback(element, message, state) {
  element.textContent = message;
  element.dataset.state = state;
}

function initGuide() {
  const config = readJSON("guide-config");
  if (!config) return;
  const key = `vce-exam-guides:v1:${config.key}`;
  const attempt = document.getElementById("attempt-draft");
  const draftStatus = document.getElementById("draft-status");
  const completeStatus = document.getElementById("completion-status");
  const completeButton = document.getElementById("mark-practised");
  const check = document.querySelector("[data-checkpoint]");
  const checkStatus = document.querySelector("[data-checkpoint-feedback]");
  const choices = check.querySelectorAll('input[type="radio"]');
  const numeric = check.querySelector('input[type="text"]');
  const modeButtons = document.querySelectorAll("[data-mode]");
  const worked = document.getElementById("worked");
  const modeDescription = document.getElementById("mode-description");
  const activity = document.getElementById("activity-details");
  const hints = Array.from(document.querySelectorAll(".hints li"));
  const hintButton = document.getElementById("reveal-hint");
  const hintCount = document.getElementById("hint-count");
  let complete = false;
  let storage;
  try {
    storage = window.localStorage;
    const saved = JSON.parse(storage.getItem(key) || "{}") || {};
    if (typeof saved.draft === "string") attempt.value = saved.draft;
    if (numeric && typeof saved.answer === "string") numeric.value = saved.answer;
    for (const choice of choices) choice.checked = choice.value === saved.answer;
    complete = saved.complete === true;
  } catch {
    storage = null;
    draftStatus.textContent = "Browser storage is unavailable. You can still practise for this visit.";
  }
  const answer = () => numeric?.value ?? check.querySelector('input[type="radio"]:checked')?.value ?? "";
  function save() {
    if (!storage) return;
    try {
      storage.setItem(key, JSON.stringify({ draft: attempt.value, answer: answer(), complete }));
      if (draftStatus.textContent !== "Attempt saved on this device.") {
        draftStatus.textContent = "Attempt saved on this device.";
      }
    } catch {
      storage = null;
      draftStatus.textContent = "This attempt could not be saved in the browser.";
    }
  }
  function updateCompletion() {
    completeButton.setAttribute("aria-pressed", String(complete));
    completeButton.textContent = complete ? "Mark as in progress" : "Mark as practised";
    completeStatus.textContent = complete ? "Marked as practised." : "This question is still in progress.";
  }
  let revealed = 0;
  function updateHints() {
    hints.forEach((hint, index) => { hint.hidden = index >= revealed; });
    hintButton.disabled = revealed === hints.length;
    hintButton.textContent = revealed === 0 ? "Reveal first hint"
      : revealed === hints.length ? "All hints revealed" : "Reveal next hint";
    hintCount.textContent = `${revealed} of ${hints.length} revealed`;
  }
  function mode(name) {
    for (const button of modeButtons) button.setAttribute("aria-pressed", String(button.dataset.mode === name));
    worked.open = name === "learn";
    if (name === "practice") {
      revealed = 0;
      updateHints();
    }
    modeDescription.textContent = name === "learn"
      ? "Read the worked reasoning alongside the paper."
      : "Reveal hints or worked reasoning when you need them.";
  }
  check.addEventListener("submit", event => {
    event.preventDefault();
    const value = answer();
    if (!value.trim()) {
      feedback(checkStatus, numeric ? "Enter an answer to check." : "Choose an answer to check.", "prompt");
      return;
    }
    const parsed = numeric ? numberFromText(value) : Number(value);
    if (!Number.isFinite(parsed)) {
      feedback(checkStatus, "Enter a number or a fraction such as 3/4.", "prompt");
      return;
    }
    const correct = numeric
      ? Math.abs(parsed - config.check.value) <= (config.check.tolerance ?? 1e-9)
      : parsed === config.check.answer;
    feedback(checkStatus, correct ? config.check.success : "Try that step again, or reveal a hint.", correct ? "correct" : "retry");
    save();
  });
  check.addEventListener("input", () => {
    checkStatus.textContent = "";
    save();
  });
  attempt.addEventListener("input", save);
  completeButton.addEventListener("click", () => {
    complete = !complete;
    updateCompletion();
    save();
  });
  for (const button of modeButtons) button.addEventListener("click", () => mode(button.dataset.mode));
  hintButton.addEventListener("click", () => {
    if (revealed < hints.length) revealed += 1;
    updateHints();
  });
  const resetActivity = initActivity(config.activity);
  document.getElementById("reset-attempt").addEventListener("click", () => {
    if ((attempt.value || answer() || complete) && !window.confirm("Clear your saved attempt for this question?")) return;
    attempt.value = "";
    check.reset();
    checkStatus.textContent = "";
    complete = false;
    updateCompletion();
    mode("practice");
    activity.open = false;
    resetActivity();
    try {
      storage?.removeItem(key);
      draftStatus.textContent = "Attempt cleared.";
    } catch {
      draftStatus.textContent = "The visible attempt was cleared. The browser did not clear its saved copy.";
    }
  });
  const openActivity = () => { if (window.location.hash === "#activity") activity.open = true; };
  document.querySelector('.guide-sidebar a[href="#activity"]').addEventListener("click", () => { activity.open = true; });
  window.addEventListener("hashchange", openActivity);
  openActivity();
  updateCompletion();
}

function initActivity(activity) {
  const panel = document.getElementById("activity-details");
  if (activity.kind === "choice") {
    const form = panel.querySelector("[data-variation]");
    const output = panel.querySelector("[data-variation-feedback]");
    form.addEventListener("submit", event => {
      event.preventDefault();
      const selected = form.querySelector('input[type="radio"]:checked');
      if (!selected) {
        feedback(output, "Choose a result to compare.", "prompt");
        return;
      }
      const correct = Number(selected.value) === activity.answer;
      feedback(output, `${correct ? "Yes." : "Compare with the model."} ${activity.reason}`, correct ? "correct" : "retry");
    });
    form.addEventListener("change", () => { output.textContent = ""; });
    return () => {
      form.reset();
      output.textContent = "";
    };
  }
  const slider = document.getElementById("activity-slider");
  const value = document.getElementById("activity-value");
  const output = document.getElementById("activity-output");
  const canvas = panel.querySelector("[data-lab-graph]");
  const render = () => {
    const selected = Number(slider.value);
    value.value = formatNumber.format(selected);
    if (activity.kind === "tangent") {
      drawTangent(canvas, selected, false);
      output.textContent = `Point (${formatNumber.format(selected)}, ${formatNumber.format(selected ** 2)}). Tangent gradient ${formatNumber.format(2 * selected)}.`;
    } else if (activity.kind === "lights") {
      const { distance, area } = drawLights(canvas, selected);
      output.textContent = `Distance between lights ${formatNumber.format(distance)} m. Triangle area ${formatNumber.format(area)} m².`;
    } else if (activity.kind === "median") {
      const values = [2, 4, 6, 10, 12, 14, selected].sort((a, b) => a - b);
      const note = document.createElement("p");
      note.textContent = `Median ${values[3]}`;
      const sequence = document.createElement("ol");
      sequence.className = "number-line";
      sequence.setAttribute("aria-label", "Ordered observations");
      for (const [index, number] of values.entries()) {
        const item = document.createElement("li");
        item.textContent = String(number);
        if (index === 3) item.className = "median";
        sequence.append(item);
      }
      output.replaceChildren(sequence, note);
    } else if (activity.kind === "percentage") {
      const minutes = formatNumber.format(0.9 * selected);
      const bar = document.createElement("progress");
      bar.max = 100;
      bar.value = selected;
      bar.setAttribute("aria-label", "Percentage of journey stopped");
      const note = document.createElement("p");
      note.textContent = `${selected}% of 90 minutes is ${minutes} minutes.`;
      output.replaceChildren(bar, note);
    }
  };
  slider.addEventListener("input", render);
  panel.addEventListener("toggle", () => { if (panel.open) render(); });
  if (canvas) observeCanvas(canvas, () => { if (panel.open) render(); });
  return () => { slider.value = activity.start; };
}

function observeCanvas(canvas, draw) {
  if ("ResizeObserver" in window) {
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
  } else {
    window.addEventListener("resize", draw);
  }
  draw();
}

function canvasFrame(canvas) {
  const size = canvas.getBoundingClientRect();
  if (size.width === 0 || size.height === 0) return null;
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(size.width * ratio);
  canvas.height = Math.round(size.height * ratio);
  const context = canvas.getContext("2d");
  if (!context) return null;
  context.scale(ratio, ratio);
  return { context, width: size.width, height: size.height };
}

function stroke(context, points, color, width) {
  context.beginPath();
  context.moveTo(...points[0]);
  for (const point of points.slice(1)) context.lineTo(...point);
  context.strokeStyle = color;
  context.lineWidth = width;
  context.stroke();
}

function drawTangent(canvas, x0, dark) {
  const frame = canvasFrame(canvas);
  if (!frame) return;
  const { context, width, height } = frame;
  const scale = Math.min(width / 9, height / 12);
  const origin = [width * 0.5, height * 0.82];
  const x = value => origin[0] + value * scale;
  const y = value => origin[1] - value * scale;
  const grid = dark ? "#29416a" : "#dde6f5";
  const axes = dark ? "#8095b8" : "#8495b0";
  for (let i = -Math.ceil(width / scale / 2); i <= width / scale / 2; i += 1) {
    stroke(context, [[x(i), 0], [x(i), height]], grid, 1);
  }
  for (let i = -3; i <= Math.ceil(height / scale); i += 1) {
    stroke(context, [[0, y(i)], [width, y(i)]], grid, 1);
  }
  stroke(context, [[0, y(0)], [width, y(0)]], axes, 1);
  stroke(context, [[x(0), 0], [x(0), height]], axes, 1);
  const points = Array.from({ length: 161 }, (_, i) => {
    const value = (i - 80) / 16;
    return [x(value), y(value ** 2)];
  });
  stroke(context, points, dark ? "#89c7ff" : "#1957cf", 3);
  const half = width / scale / 2;
  const tangentY = value => 2 * x0 * value - x0 ** 2;
  stroke(context, [[x(-half), y(tangentY(-half))], [x(half), y(tangentY(half))]],
    dark ? "#a4ecbd" : "#14745f", 2.5);
  context.beginPath();
  context.arc(x(x0), y(x0 ** 2), 5, 0, 2 * Math.PI);
  context.fillStyle = dark ? "#f7fbff" : "#142e5c";
  context.fill();
  context.font = "12px system-ui";
  context.fillStyle = axes;
  context.fillText("x", width - 19, y(0) + 16);
  context.fillText("y", x(0) + 7, 15);
  context.fillText("0", x(0) + 7, y(0) + 16);
}

function drawLights(canvas, time) {
  const position = time * 10;
  const maximum = 100 - position;
  const distance = Math.hypot(position, maximum, maximum - position);
  const area = Math.sqrt(3) * distance ** 2 / 4;
  const frame = canvasFrame(canvas);
  if (!frame) return { distance, area };
  const { context, width, height } = frame;
  const unit = Math.min(width / 210, height / 160);
  const project = ([x, y, z]) => [width * 0.45 + unit * (-0.55 * x + y),
    height * 0.68 + unit * (0.35 * x - z)];
  const origin = project([0, 0, 0]);
  const endpoints = [project([100, 0, 0]), project([0, 100, 0]), project([0, 0, 100])];
  const colours = ["#b23952", "#886400", "#275ad4"];
  const axes = ["x", "y", "z"];
  const dots = [project([maximum, position, 0]), project([0, maximum, position]), project([position, 0, maximum])];
  context.font = "12px system-ui";
  endpoints.forEach((end, index) => {
    stroke(context, [origin, end], "#a8b5c9", 1.2);
    stroke(context, [end, endpoints[(index + 1) % 3]], "#b8c4d6", 1.2);
    context.fillStyle = "#596e8b";
    context.fillText(axes[index], end[0] + (index === 0 ? -13 : 8), end[1] + (index === 2 ? -5 : 1));
  });
  stroke(context, [...dots, dots[0]], "#647da8", 2);
  dots.forEach(([x, y], index) => {
    context.beginPath();
    context.arc(x, y, 6, 0, 2 * Math.PI);
    context.fillStyle = colours[index];
    context.fill();
    context.fillText(["R", "Y", "B"][index], x + 10, y - 8);
  });
  return { distance, area };
}

initGroupFilter();
initSearch();
initPaperFilter();
initPaperCopy();
initGuide();
const heroGraph = document.querySelector("[data-hero-graph]");
if (heroGraph) observeCanvas(heroGraph, () => drawTangent(heroGraph, 1, true));
