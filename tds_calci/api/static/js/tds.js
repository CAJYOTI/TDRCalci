// Non-salary TDS: live calculate, split ribbon, threshold meter aur receipt.

import { $, $$, api, esc, safeUrl, inr, countUp, fmtDate, liveRunner, setError, todayISO, toast } from "./core.js";
import { rateShort } from "./rules.js";
import { addToRegister } from "./register.js";

let rulesByCode = new Map();
let last = null; // latest result + us request ka input

const num = id => parseFloat($(id).value || 0);

function payload() {
  const ldc = $("#tds-ldc").value;
  return {
    section: $("#tds-section").value,
    amount: num("#tds-amount"),
    gst_amount: num("#tds-gst"),
    prior_ytd_amount: num("#tds-ytd"),
    payee_type: $('input[name="tds-payee"]:checked').value,
    transaction_date: $("#tds-date").value || null,
    lower_deduction_rate: ldc === "" ? null : parseFloat(ldc),
    pan_available: $("#tds-pan").checked,
    is_senior_citizen: $("#tds-senior").checked,
    is_specified_person: $("#tds-specified").checked
  };
}

/* ---------- Split ribbon ---------- */
const H = 190, GAP = 34;

function band(srcTop, srcBottom, dstTop, dstBottom) {
  return `M8 ${srcTop} C300 ${srcTop} 300 ${dstTop} 600 ${dstTop} L600 ${dstBottom} C300 ${dstBottom} 300 ${srcBottom} 8 ${srcBottom} Z`;
}

function drawRibbon(r) {
  const parts = [
    [".r-net", Math.max(0, r.net_payable - r.gst_excluded)],
    [".r-tds", r.tds_amount],
    [".r-gst", r.gst_excluded]
  ];
  const total = parts.reduce((s, [, v]) => s + v, 0);
  const live = parts.filter(([, v]) => v > 0).length;
  const room = H - GAP * Math.max(0, live - 1);
  const minH = 11;
  // Chhota hissa bhi dikhe, isliye minimum height; baaki proportion mein.
  const raw = parts.map(([, v]) => (v > 0 && total ? Math.max(minH, (v / total) * H) : 0));
  const sum = raw.reduce((s, v) => s + v, 0) || 1;
  let src = 0, dst = 0;
  parts.forEach(([sel], i) => {
    const sh = (raw[i] / sum) * H, dh = (raw[i] / sum) * room;
    const path = $("#ribbon " + sel);
    const d = band(src, src + sh, dst, dst + dh);
    path.setAttribute("d", d);
    path.style.d = `path("${d}")`;
    path.style.opacity = raw[i] ? 1 : 0;
    src += sh;
    if (raw[i]) dst += dh + GAP;
  });
}

/* ---------- Threshold meter ---------- */
function meters(r, input) {
  const rule = rulesByCode.get(r.section_code);
  if (!rule) return "";
  const items = [];
  if (rule.threshold_monthly != null) items.push(["This month against the monthly threshold", r.taxable_amount, rule.threshold_monthly]);
  if (rule.threshold_single != null) items.push(["This payment against the single-payment threshold", r.taxable_amount, rule.threshold_single]);
  if (rule.threshold_annual != null) {
    let limit = rule.threshold_annual;
    if (input.is_senior_citizen && rule.threshold_annual_senior != null) limit = rule.threshold_annual_senior;
    else if (input.is_specified_person && rule.threshold_annual_specified_person != null) limit = rule.threshold_annual_specified_person;
    items.push(["Year to date against the annual threshold", input.prior_ytd_amount + r.taxable_amount, limit]);
  }
  return items.filter(([, , limit]) => limit > 0).map(([label, used, limit]) => {
    const max = Math.max(used, limit * 1.25);
    const over = used > limit;
    return `<div class="meter ${over ? "over" : ""}">
      <div class="meter-head"><span>${label}</span><span>${inr(used)} of ${inr(limit)}${over ? `, over by ${inr(used - limit)}` : `, ${inr(limit - used)} left`}</span></div>
      <div class="meter-track"><div class="meter-fill" style="--w:${(used / max) * 100}%"></div><div class="meter-mark" style="--m:${(limit / max) * 100}%"></div></div>
    </div>`;
  }).join("");
}

function render(r, input) {
  const stage = $("#tds-stage");
  stage.classList.remove("stale");
  const figure = $("#tds-figure");
  figure.classList.toggle("zero", r.tds_amount === 0);
  countUp(figure, r.tds_amount);
  $("#peek-value").textContent = inr(r.tds_amount);

  $("#tds-verdict").innerHTML = [
    r.threshold_exceeded ? `<span class="tag warn">${esc(r.applicable_rate)}% applies</span>` : `<span class="tag ok">No deduction needed</span>`,
    r.no_pan_applied ? `<span class="tag bad">Higher rate, no PAN</span>` : "",
    input.lower_deduction_rate !== null ? `<span class="tag">Form 128 rate used</span>` : ""
  ].join("");

  drawRibbon(r);
  $("#tds-legend").innerHTML = [
    ["Pay to payee", r.net_payable, "--net"],
    ["Deposit as TDS", r.tds_amount, "--tds"],
    r.gst_excluded > 0 ? ["GST, no TDS on it", r.gst_excluded, "--gst"] : null,
    ["Gross amount", r.gross_amount, "--brand"]
  ].filter(Boolean).map(([k, v, c]) => `<div style="--c:var(${c})"><dt>${k}</dt><dd>${inr(v)}</dd></div>`).join("");

  $("#tds-threshold").innerHTML = meters(r, input);

  const open = $("#tds-details details")?.open ?? false;
  $("#tds-details").innerHTML = `
    <dl class="facts">
      <div><dt>Section</dt><dd>${esc(r.act_section)}</dd></div>
      <div><dt>Earlier section</dt><dd>${esc(r.legacy_section)}</dd></div>
      <div><dt>Taxable amount</dt><dd>${inr(r.taxable_amount)}</dd></div>
      <div><dt>Return form</dt><dd>${esc(r.return_form)}</dd></div>
    </dl>
    <details class="why"${open ? " open" : ""}>
      <summary>How this was worked out</summary>
      <ol>${r.explanation.map(e => `<li>${esc(e)}</li>`).join("")}</ol>
    </details>
    <p style="margin-top:12px"><a class="tag" href="${safeUrl(r.source_url)}" target="_blank" rel="noopener noreferrer">Open the official source</a></p>`;

  $$("#tds-stage .actions .btn").forEach(b => { b.disabled = false; });
}

function fail(message) {
  last = null;
  setError($("#tds-err"), message);
  $("#tds-stage").classList.add("stale");
  $("#peek-value").textContent = "Check inputs";
  $$("#tds-stage .actions .btn").forEach(b => { b.disabled = true; });
}

const calculate = liveRunner(async isLatest => {
  if (!$("#tds-section").value) return;
  const input = payload();
  const result = await api("/api/tds", input);
  if (!isLatest()) return;
  setError($("#tds-err"), "");
  last = { result, input };
  render(result, input);
}, fail);

export function selectSection(code) {
  const rule = rulesByCode.get(code);
  if (!rule) return;
  $("#tds-section").value = code;
  $("#section-picker .picker-text").innerHTML =
    `<strong>${esc(rule.category)}</strong><span>${esc(rule.code)}, earlier ${esc(rule.legacy_section)}, rate ${esc(rateShort(rule))}</span>`;
  try { localStorage.setItem("tdscalci-section", code); } catch { /* ignore */ }
  calculate.now();
}

function summaryText() {
  const { result: r, input } = last;
  return [
    `${r.category} - ${r.act_section} (earlier ${r.legacy_section})`,
    `Date: ${input.transaction_date || "not given"}`,
    `Gross: ${inr(r.gross_amount)}  Taxable: ${inr(r.taxable_amount)}`,
    `TDS @ ${r.applicable_rate}%: ${inr(r.tds_amount)}`,
    `Net payable: ${inr(r.net_payable)}`,
    `Return: ${r.return_form}`
  ].join("\n");
}

// Print mein animation ke beech ka number nahi, asli final value aur poora hisaab jaye.
function preparePrint() {
  if (!last) return;
  const { result: r, input } = last;
  $("#tds-figure").textContent = inr(r.tds_amount);
  $("#tds-print-head").textContent =
    `${r.category}. Credit or payment date: ${input.transaction_date ? fmtDate(input.transaction_date) : "not given"}.`;
  const why = $("#tds-details details");
  if (why && !why.open) { why.dataset.wasClosed = "1"; why.open = true; }
}

export function initTDS(rules) {
  rulesByCode = new Map(rules.map(r => [r.code, r]));
  const form = $("#tds-form");
  $("#tds-date").value = todayISO();
  form.addEventListener("input", () => calculate());
  form.addEventListener("change", () => calculate());
  form.addEventListener("submit", e => { e.preventDefault(); calculate.now(); });

  $("#tds-save").addEventListener("click", () => { if (last) { addToRegister(last); toast("Saved to register"); } });
  $("#tds-copy").addEventListener("click", async () => {
    if (!last) return;
    try { await navigator.clipboard.writeText(summaryText()); toast("Summary copied"); }
    catch { toast("Copy was blocked by the browser"); }
  });
  $("#tds-print").addEventListener("click", () => window.print());
  window.addEventListener("beforeprint", preparePrint);
  window.addEventListener("afterprint", () => {
    const why = $("#tds-details details");
    if (why && why.dataset.wasClosed) { why.open = false; delete why.dataset.wasClosed; }
  });
  $("#peek").addEventListener("click", () => $("#tds-stage").scrollIntoView({ behavior: "smooth", block: "start" }));

  // Mobile "peek" bar tabhi dikhe jab result screen par na ho.
  new IntersectionObserver(([entry]) => {
    document.body.dataset.stageVisible = entry.isIntersecting;
    updatePeek();
  }, { threshold: 0.15 }).observe($("#tds-figure"));

  let saved = null;
  try { saved = localStorage.getItem("tdscalci-section"); } catch { /* ignore */ }
  selectSection(rulesByCode.has(saved) ? saved : rules[0].code);
}

export function updatePeek() {
  $("#peek").hidden = $("#panel-tds").hidden || document.body.dataset.stageVisible === "true";
}
