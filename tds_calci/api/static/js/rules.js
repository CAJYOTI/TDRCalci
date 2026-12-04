// Rule table ke views: section palette (Ctrl+K) aur rate chart.
// Saari rate aur threshold /api/sections se aati hain; yahan kuch hardcode nahi.

import { $, $$, esc, safeUrl, inr } from "./core.js";

const RATE_NAMES = { individual_huf: "Individual / HUF", other: "Others", default: "All payees" };

export function rateList(rule) {
  const r = rule.rates;
  if (r.individual_huf !== undefined && r.other !== undefined && r.individual_huf !== r.other) {
    return [[RATE_NAMES.individual_huf, r.individual_huf], [RATE_NAMES.other, r.other]];
  }
  return [[RATE_NAMES.default, r.default]];
}

export const rateShort = rule => rateList(rule).map(([, v]) => `${v}%`).join(" / ");

export function thresholdList(rule) {
  const out = [];
  const add = (key, label) => { if (rule[key] !== null && rule[key] !== undefined) out.push([label, rule[key]]); };
  add("threshold_monthly", "per month");
  add("threshold_single", "single payment");
  add("threshold_annual", "per year");
  add("threshold_annual_senior", "per year, senior citizen");
  add("threshold_annual_specified_person", "per year, specified person");
  return out;
}

const thresholdText = rule => {
  const list = thresholdList(rule);
  if (!list.length) return "No threshold";
  return list.map(([label, v]) => (v === 0 ? "From the first rupee" : `${inr(v)} ${label}`)).join("; ");
};

function matches(rule, query) {
  const hay = `${rule.category} ${rule.code} ${rule.act_section} ${rule.legacy_section} ${rule.notes || ""}`.toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every(word => hay.includes(word));
}

// Old section number ka exact match sabse upar aaye.
function search(rules, query) {
  const q = query.trim().toLowerCase();
  const score = r => (r.legacy_section.toLowerCase() === q ? 0 : r.category.toLowerCase().startsWith(q) ? 1 : 2);
  const found = rules.filter(r => matches(r, q));
  return q ? found.sort((a, b) => score(a) - score(b)) : found;
}

export function initPalette(rules, onPick) {
  const dialog = $("#palette"), input = $("#palette-q"), list = $("#palette-list");
  let found = rules, active = 0;

  const paint = () => {
    list.innerHTML = found.length ? found.map((r, i) => `
      <li role="option" id="opt-${i}" data-code="${esc(r.code)}" aria-selected="${i === active}">
        <strong>${esc(r.category)}</strong><em>${esc(rateShort(r))}</em>
        <small>${esc(r.code)}, earlier ${esc(r.legacy_section)}</small>
      </li>`).join("") : `<li class="none">No section matches. Try a word such as rent, or an old number such as 194C.</li>`;
    input.setAttribute("aria-activedescendant", found.length ? `opt-${active}` : "");
    $(`#opt-${active}`)?.scrollIntoView({ block: "nearest" });
  };
  const select = index => {
    const rule = found[index];
    if (!rule) return;
    dialog.close();
    onPick(rule.code);
  };
  const open = () => {
    if (dialog.open) return;
    input.value = ""; found = rules; active = 0;
    dialog.showModal(); paint(); input.focus();
  };

  input.addEventListener("input", () => { found = search(rules, input.value); active = 0; paint(); });
  input.addEventListener("keydown", e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const delta = e.key === "ArrowDown" ? 1 : -1;
      active = found.length ? (active + delta + found.length) % found.length : 0;
      paint();
    } else if (e.key === "Enter") { e.preventDefault(); select(active); }
  });
  list.addEventListener("click", e => {
    const li = e.target.closest("li[data-code]");
    if (li) select(found.findIndex(r => r.code === li.dataset.code));
  });
  dialog.addEventListener("click", e => { if (e.target === dialog) dialog.close(); });
  $("#open-palette").addEventListener("click", open);
  $("#section-picker").addEventListener("click", open);
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); open(); }
  });
}

export function initRateChart(rules, onPick) {
  const table = $("#rules-table"), input = $("#rules-q");
  const paint = () => {
    const found = search(rules, input.value);
    $("#rules-count").textContent = `${found.length} of ${rules.length} entries`;
    table.innerHTML = `
      <thead><tr><th>Nature of payment</th><th>Earlier</th><th>Rate</th><th>Threshold</th><th>Return</th><th><span class="sr-only">Actions</span></th></tr></thead>
      <tbody>${found.map(r => `
        <tr>
          <td><strong>${esc(r.category)}</strong><span class="sub">${esc(r.act_section)}</span></td>
          <td class="mono" data-h="Earlier">${esc(r.legacy_section)}</td>
          <td data-h="Rate">${rateList(r).map(([n, v]) => `<strong>${esc(v)}%</strong> <span class="sub">${esc(n)}</span>`).join("")}</td>
          <td data-h="Threshold">${esc(thresholdText(r))}</td>
          <td data-h="Return">${esc(r.return_form)}</td>
          <td><button type="button" class="link-btn" data-use="${esc(r.code)}">Calculate</button>
              <a class="link-btn" href="${safeUrl(r.source_url)}" target="_blank" rel="noopener noreferrer">Source</a></td>
        </tr>`).join("")}
      </tbody>`;
  };
  input.addEventListener("input", paint);
  table.addEventListener("click", e => {
    const btn = e.target.closest("[data-use]");
    if (btn) onPick(btn.dataset.use);
  });
  paint();
}
