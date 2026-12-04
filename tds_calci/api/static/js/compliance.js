// Interest aur late fee: timeline + total. Header ki deposit deadline bhi yahin se.

import { $, api, esc, inr, fmtDate, liveRunner, setError, todayISO } from "./core.js";

const DATE_IDS = ["comp-deductible", "comp-deduction", "comp-deposit"];

function payload() {
  return {
    tds_amount: parseFloat($("#comp-tds").value || 0),
    deductible_date: $("#comp-deductible").value,
    deduction_date: $("#comp-deduction").value,
    deposit_date: $("#comp-deposit").value,
    return_due_date: $("#comp-ret-due").value || null,
    return_filed_date: $("#comp-ret-filed").value || null,
    is_government_deductor: $("#comp-govt").checked,
    is_challan_cum_statement: $("#comp-challan").checked
  };
}

function timeline(r, input) {
  const late = input.deposit_date > r.deposit_due_date;
  const events = [
    [input.deductible_date, "Deductible", "--brand"],
    [input.deduction_date, "Deducted", r.months_late_deduction ? "--tds" : "--brand"],
    [r.deposit_due_date, "Deposit due", "--gst"],
    [input.deposit_date, late ? "Deposited late" : "Deposited in time", late ? "--bad" : "--net"]
  ].sort((a, b) => a[0].localeCompare(b[0]));
  return `<ol class="timeline">${events.map(([date, label, c]) =>
    `<li style="--c:var(${c})"><b>${esc(fmtDate(date))}</b><span>${label}</span></li>`).join("")}</ol>`;
}

function render(r, input) {
  const extra = Math.round((r.total_interest + r.late_filing_fee) * 100) / 100;
  const g = r.governing_sections;
  const open = $("#comp-out details")?.open ?? false;
  $("#comp-out").innerHTML = `
    <div class="stage-top">
      <div>
        <div class="figure-label">Total to pay, tax included</div>
        <div class="figure plain-ink">${inr(r.total_payable_with_tds)}</div>
      </div>
      <div class="verdict">
        ${extra > 0 ? `<span class="tag bad">${inr(extra)} extra for delay</span>` : `<span class="tag ok">No interest or fee</span>`}
        ${r.transition_split_applied ? `<span class="tag warn">Spans both Acts</span>` : ""}
      </div>
    </div>
    ${timeline(r, input)}
    <dl class="legend">
      <div style="--c:var(--tds)"><dt>TDS</dt><dd>${inr(r.tds_amount)}</dd></div>
      <div style="--c:var(--bad)"><dt>Late deduction, ${r.months_late_deduction} month(s)</dt><dd>${inr(r.interest_late_deduction)}</dd></div>
      <div style="--c:var(--bad)"><dt>Late deposit, ${r.months_late_deposit} month(s)</dt><dd>${inr(r.interest_late_deposit)}</dd></div>
      <div style="--c:var(--gst)"><dt>Return fee, ${r.days_late_return} day(s)</dt><dd>${inr(r.late_filing_fee)}</dd></div>
    </dl>
    <dl class="facts">
      <div><dt>Interest</dt><dd>${esc(g.interest)}, earlier ${esc(g.legacy_interest)}</dd></div>
      <div><dt>Late fee</dt><dd>${esc(g.late_fee)}, earlier ${esc(g.legacy_late_fee)}</dd></div>
      <div><dt>Due dates</dt><dd>${esc(g.rules)}</dd></div>
    </dl>
    <details class="why"${open ? " open" : ""}>
      <summary>How this was worked out</summary>
      <ol>${r.explanation.map(e => `<li>${esc(e)}</li>`).join("")}</ol>
    </details>`;
}

const calculate = liveRunner(async isLatest => {
  const input = payload();
  if (DATE_IDS.some(id => !$("#" + id).value)) throw new Error("Fill the deductible, deducted and deposited dates.");
  const result = await api("/api/compliance", input);
  if (!isLatest()) return;
  setError($("#comp-err"), "");
  $("#comp-out").style.opacity = 1;
  render(result, input);
}, message => {
  setError($("#comp-err"), message);
  $("#comp-out").style.opacity = .35;
});

// Aaj kaata gaya tax kab tak jama karna hai: engine se poochha jata hai, UI mein rule nahi.
async function showDeadline() {
  const today = todayISO();
  try {
    const r = await api("/api/compliance", { tds_amount: 0, deductible_date: today, deduction_date: today, deposit_date: today });
    const days = Math.round((new Date(r.deposit_due_date) - new Date(today)) / 86400000);
    const el = $("#deadline");
    el.innerHTML = `<b>${days}</b><span><strong>days to deposit today's TDS</strong>Due ${esc(fmtDate(r.deposit_due_date))} for a non-government deductor</span>`;
    el.hidden = false;
  } catch (err) {
    console.warn("Deadline unavailable:", err.message);
  }
}

export function initCompliance() {
  const form = $("#comp-form");
  DATE_IDS.forEach(id => { $("#" + id).value = todayISO(); });
  form.addEventListener("input", () => calculate());
  form.addEventListener("change", () => calculate());
  form.addEventListener("submit", e => { e.preventDefault(); calculate.now(); });
  calculate.now();
  showDeadline();
}
