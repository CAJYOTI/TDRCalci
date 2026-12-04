// Shared helpers: DOM, escaping, formatting, API calls, theme aur toast.

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// Server ya web se aaya koi bhi text innerHTML mein bina escape ke nahi jata.
export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

// Sirf http/https links allow; javascript: jaise URL block.
export function safeUrl(url) {
  return /^https?:\/\//i.test(String(url)) ? esc(url) : "#";
}

export function inr(value) {
  const n = Number(value) || 0;
  const digits = Number.isInteger(n) ? 0 : 2;
  return "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: 2 });
}

// Lakh / crore mein padhne layak roop, input ke neeche dikhta hai.
export function inrWords(value) {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 100000) return "";
  const [div, unit] = n >= 10000000 ? [10000000, "crore"] : [100000, "lakh"];
  return `${(n / div).toLocaleString("en-IN", { maximumFractionDigits: 2 })} ${unit}`;
}

// Local date (UTC nahi), warna India mein subah ek din peeche dikhega.
export function todayISO() {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export function fmtDate(iso) {
  if (!iso) return "";
  return new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

const running = new WeakMap();
// Number ko purani value se nayi value tak ginta hua dikhata hai.
export function countUp(el, to) {
  cancelAnimationFrame(running.get(el));
  const from = Number(el.dataset.value || 0);
  el.dataset.value = to;
  if (reducedMotion() || from === to || document.hidden) { el.textContent = inr(to); return; }
  const start = performance.now();
  const step = now => {
    const p = Math.min(1, (now - start) / 500);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = inr(p === 1 ? to : Math.round(from + (to - from) * eased));
    if (p < 1) running.set(el, requestAnimationFrame(step));
  };
  running.set(el, requestAnimationFrame(step));
}

function errorText(detail, response) {
  if (Array.isArray(detail)) {
    return detail.map(d => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
  }
  return detail || `Request failed with HTTP ${response.status}.`;
}

export async function api(path, body) {
  const init = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  };
  let response;
  try { response = await fetch(path, init); }
  catch { throw new Error("The TDSCalci server is not reachable. Start it again and retry."); }
  let data = null;
  try { data = await response.json(); } catch { /* non-JSON error page; neeche handle hota hai */ }
  if (!response.ok || data === null) throw new Error(errorText(data?.detail, response));
  return data;
}

export function setError(el, message) {
  el.textContent = message || "";
  el.hidden = !message;
}

export function setBusy(btn, busy) {
  btn.disabled = busy;
  btn.classList.toggle("busy", busy);
}

// Typing ke dauran live calculate: debounce + purane response ko ignore.
export function liveRunner(task, onError, delay = 220) {
  let timer, ticket = 0;
  const run = async () => {
    const mine = ++ticket;
    const isLatest = () => mine === ticket;
    try { await task(isLatest); }
    catch (err) { if (isLatest()) onError(err.message); }
  };
  const schedule = () => { clearTimeout(timer); timer = setTimeout(run, delay); };
  schedule.now = () => { clearTimeout(timer); return run(); };
  return schedule;
}

let toastTimer;
export function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2400);
}

export function store(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(key));
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* private mode: storage na ho to bhi app chalta rahe */ }
  return null;
}

export function initTheme() {
  const apply = theme => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("tdscalci-theme", theme); } catch { /* ignore */ }
    $$("[data-set-theme]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.setTheme === theme)));
  };
  $$("[data-set-theme]").forEach(b => b.addEventListener("click", () => apply(b.dataset.setTheme)));
  apply(document.documentElement.dataset.theme || "dusk");
}

export function initAmountWords() {
  $$("[data-words]").forEach(el => {
    const input = $("#" + el.dataset.words);
    const update = () => { el.textContent = inrWords(input.value); };
    input.addEventListener("input", update);
    update();
  });
}
