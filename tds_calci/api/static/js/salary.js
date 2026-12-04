// Salary TDS: dono regime ek saath calculate karke compare karta hai.

import { $, $$, api, esc, inr, inrWords, liveRunner, setError } from "./core.js";

const NAMES = { new: "New regime", old: "Old regime" };
let results = null;
let chosen = null; // user ne click na kiya ho to sasta regime dikhta hai

function bars(rows) {
  const max = Math.max(1, ...rows.map(r => r[1]));
  return `<div class="bars">${rows.map(([label, value, color]) => `
    <div class="bar"><span>${label}</span><i style="--w:${(value / max) * 100}%;--c:var(${color})"></i><b>${inr(value)}</b></div>`).join("")}</div>`;
}

function render() {
  const cheaper = results.new.annual_tds <= results.old.annual_tds ? "new" : "old";
  const saving = Math.abs(results.new.annual_tds - results.old.annual_tds);
  const view = chosen || cheaper;

  $("#sal-regimes").innerHTML = ["new", "old"].map(key => {
    const r = results[key];
    const badge = saving === 0 ? `<span class="tag">Same tax</span>`
      : key === cheaper ? `<span class="tag ok">Saves ${inr(Math.round(saving))} a year</span>` : "";
    return `<button type="button" class="regime" role="radio" aria-checked="${key === view}" data-regime="${key}">
      <span class="regime-name">${NAMES[key]}${badge}</span>
      <span class="regime-fig">${inr(r.monthly_tds)}</span>
      <span class="regime-sub">per month, ${inr(r.annual_tds)} a year</span>
    </button>`;
  }).join("");

  const r = results[view];
  const open = $("#sal-detail details")?.open ?? false;
  $("#sal-detail").innerHTML = `
    <h2>${NAMES[view]}: from salary to tax</h2>
    ${bars([
      ["Gross salary", r.annual_gross_salary, "--brand"],
      ["Standard deduction", r.standard_deduction, "--gst"],
      ["Other deductions", r.other_deductions, "--gst"],
      ["Taxable income", r.taxable_income, "--net"]
    ])}
    <h3>Tax on that income</h3>
    ${bars([
      ["Slab tax", r.slab_tax, "--tds"],
      ["Rebate", r.rebate_amount, "--net"],
      ["After rebate", r.tax_after_rebate, "--tds"],
      ["Health and education cess", r.health_education_cess, "--tds"],
      ["Annual TDS", r.annual_tds, "--tds"]
    ])}
    <dl class="facts">
      <div><dt>Effective rate</dt><dd>${esc(r.effective_rate_percent)}%</dd></div>
      <div><dt>Section</dt><dd>${esc(r.section)}, earlier ${esc(r.legacy_section)}</dd></div>
      <div><dt>Return</dt><dd>${esc(r.return_form)}</dd></div>
      <div><dt>Certificate</dt><dd>${esc(r.certificate_form)}</dd></div>
    </dl>
    <details class="why"${open ? " open" : ""}>
      <summary>How this was worked out</summary>
      <ol>${r.explanation.map(e => `<li>${esc(e)}</li>`).join("")}</ol>
    </details>`;
}

const calculate = liveRunner(async isLatest => {
  const base = {
    annual_gross_salary: parseFloat($("#sal-gross").value || 0),
    other_deductions: parseFloat($("#sal-ded").value || 0),
    age_category: $('input[name="sal-age"]:checked').value
  };
  const [neu, old] = await Promise.all(["new", "old"].map(regime => api("/api/salary", { ...base, regime })));
  if (!isLatest()) return;
  setError($("#sal-err"), "");
  $("#sal-detail").classList.remove("stale");
  results = { new: neu, old };
  render();
}, message => {
  setError($("#sal-err"), message);
  $("#sal-detail").classList.add("stale");
});

export function initSalary() {
  const form = $("#sal-form"), gross = $("#sal-gross"), range = $("#sal-range");
  range.addEventListener("input", () => {
    gross.value = range.value;
    $('[data-words="sal-gross"]').textContent = inrWords(range.value);
  });
  gross.addEventListener("input", () => { range.value = gross.value || 0; });
  form.addEventListener("input", () => calculate());
  form.addEventListener("change", () => calculate());
  form.addEventListener("submit", e => { e.preventDefault(); calculate.now(); });
  $("#sal-regimes").addEventListener("click", e => {
    const card = e.target.closest("[data-regime]");
    if (!card) return;
    chosen = card.dataset.regime;
    render();
    $(`[data-regime="${chosen}"]`).focus();
  });
  calculate.now();
}
