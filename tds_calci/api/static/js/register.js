// Register: user ke save kiye hue calculations, sirf is browser mein.

import { $, esc, inr, store, fmtDate, toast } from "./core.js";

const KEY = "tdscalci-register";
const read = () => (Array.isArray(store(KEY)) ? store(KEY) : []);

function paint() {
  const rows = read();
  $("#register").hidden = rows.length === 0;
  const total = rows.reduce((s, r) => s + r.tds, 0);
  $("#register-total").textContent = `${rows.length} saved in this browser, TDS ${inr(Math.round(total * 100) / 100)}`;
  $("#register-table").innerHTML = `
    <thead><tr><th>Date</th><th>Nature of payment</th><th class="num">Gross</th><th class="num">Rate</th><th class="num">TDS</th><th class="num">Net</th><th><span class="sr-only">Remove</span></th></tr></thead>
    <tbody>${rows.map((r, i) => `
      <tr>
        <td>${esc(r.date ? fmtDate(r.date) : "")}</td>
        <td>${esc(r.category)} <span class="mono">${esc(r.legacy)}</span></td>
        <td class="num">${inr(r.gross)}</td>
        <td class="num">${esc(r.rate)}%</td>
        <td class="num">${inr(r.tds)}</td>
        <td class="num">${inr(r.net)}</td>
        <td><button type="button" class="link-btn" data-remove="${i}">Remove</button></td>
      </tr>`).join("")}
    </tbody>`;
}

export function addToRegister({ result: r, input }) {
  const rows = read();
  rows.unshift({
    date: input.transaction_date, category: r.category, section: r.act_section, legacy: r.legacy_section,
    gross: r.gross_amount, taxable: r.taxable_amount, rate: r.applicable_rate, tds: r.tds_amount,
    net: r.net_payable, form: r.return_form
  });
  store(KEY, rows.slice(0, 200));
  paint();
}

// Excel formula injection se bachne ke liye = + - @ wale text ke aage quote.
function csvCell(value) {
  let s = String(value ?? "");
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return `"${s.replace(/"/g, '""')}"`;
}

function exportCsv() {
  const cols = ["date", "category", "section", "legacy", "gross", "taxable", "rate", "tds", "net", "form"];
  const csv = [cols.join(","), ...read().map(r => cols.map(c => csvCell(r[c])).join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "tds_register.csv" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function initRegister() {
  $("#register-export").addEventListener("click", exportCsv);
  $("#register-clear").addEventListener("click", () => {
    if (!confirm("Clear every saved calculation in this browser?")) return;
    store(KEY, []); paint(); toast("Register cleared");
  });
  $("#register-table").addEventListener("click", e => {
    const btn = e.target.closest("[data-remove]");
    if (!btn) return;
    const rows = read();
    rows.splice(Number(btn.dataset.remove), 1);
    store(KEY, rows); paint();
  });
  paint();
}
