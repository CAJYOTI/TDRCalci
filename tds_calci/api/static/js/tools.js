// Bulk Excel upload aur PAN / TAN / GSTIN check.

import { $, $$, api, esc, inr, liveRunner, setBusy, setError, toast } from "./core.js";

/* ---------- Bulk Excel ---------- */
function parseSummary(header) {
  // Server header mein Python dict string bhejta hai; sirf numeric keys nikalte hain.
  const pick = key => {
    const m = new RegExp(`'${key}':\\s*([0-9.]+)`).exec(header || "");
    return m ? Number(m[1]) : null;
  };
  const s = { rows: pick("rows_processed"), errors: pick("rows_with_errors"), gross: pick("total_gross"), tds: pick("total_tds") };
  return Object.values(s).includes(null) ? null : s;
}

export function initBulk() {
  const form = $("#bulk-form"), input = $("#bulk-file"), drop = $("#drop"), btn = $("#bulk-btn"), error = $("#bulk-err");

  const showFile = () => {
    const file = input.files[0];
    setError(error, "");
    btn.disabled = !file;
    $("#drop-title").textContent = file ? file.name : "Drop your register here";
    $("#drop-sub").textContent = file ? `${Math.ceil(file.size / 1024)} KB, ready to calculate` : "or click to choose an .xlsx file";
  };
  input.addEventListener("change", showFile);
  ["dragenter", "dragover"].forEach(type => drop.addEventListener(type, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(type => drop.addEventListener(type, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => {
    const file = e.dataTransfer.files[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".xlsx")) { setError(error, "That file is not .xlsx. Save the register as .xlsx and drop it again."); return; }
    const box = new DataTransfer();
    box.items.add(file);
    input.files = box.files;
    showFile();
  });
  // Zone ke bahar drop hone par browser file ko khol na de.
  ["dragover", "drop"].forEach(type => window.addEventListener(type, e => e.preventDefault()));

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!input.files.length) return;
    const body = new FormData();
    body.append("file", input.files[0]);
    setError(error, "");
    setBusy(btn, true);
    try {
      const response = await fetch("/api/bulk/excel", { method: "POST", body });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(typeof data.detail === "string" ? data.detail : `Upload failed with HTTP ${response.status}.`);
      }
      const url = URL.createObjectURL(await response.blob());
      const link = Object.assign(document.createElement("a"), { href: url, download: "tds_calculated_output.xlsx" });
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      const header = response.headers.get("X-TDS-Summary");
      const s = parseSummary(header);
      $("#bulk-out").innerHTML = s ? `
        <div class="figure-label">Total TDS across the register</div>
        <div class="figure">${inr(s.tds)}</div>
        <dl class="facts">
          <div><dt>Gross payments</dt><dd>${inr(s.gross)}</dd></div>
          <div><dt>Rows calculated</dt><dd>${s.rows}</dd></div>
          <div><dt>Rows with errors</dt><dd>${s.errors}</dd></div>
        </dl>
        ${s.errors ? `<p class="alert" style="margin-top:12px">Open the downloaded file and read the status column for the failed rows.</p>` : ""}`
        : `<h2>Workbook downloaded</h2><p class="mono">${esc(header)}</p>`;
      toast("Workbook downloaded");
    } catch (err) {
      setError(error, err.message);
    } finally {
      setBusy(btn, false);
    }
  });
}

/* ---------- Identifier check ---------- */
// Har kind ke character groups: [length, matlab, rang]
const LAYOUT = {
  PAN: [[3, "Series", "--gst"], [1, "Holder type", "--brand"], [1, "Name initial", "--net"], [4, "Number", "--tds"], [1, "Check letter", "--bad"]],
  TAN: [[3, "Area code", "--gst"], [1, "Name initial", "--net"], [5, "Number", "--tds"], [1, "Check letter", "--bad"]],
  GSTIN: [[2, "State code", "--brand"], [10, "PAN", "--net"], [1, "Registration number", "--tds"], [1, "Default letter", "--gst"], [1, "Checksum", "--bad"]]
};

function detect(value) {
  if (value.length > 10 || /^\d/.test(value)) return "GSTIN";
  return /^[A-Z]{4}\d/.test(value) ? "TAN" : "PAN";
}

export function initValidator() {
  const form = $("#val-form"), input = $("#val-value"), out = $("#val-out");
  const kindNow = value => {
    const picked = $('input[name="val-kind"]:checked').value;
    return picked === "AUTO" ? detect(value) : picked;
  };

  const tiles = (value, kind) => {
    let i = 0;
    const html = LAYOUT[kind].flatMap(([n, , c]) => Array.from({ length: n }, () => {
      const ch = value[i++] || "";
      return `<span class="tile ${i === value.length ? "filled" : ""}" style="--c:var(${c})">${esc(ch)}</span>`;
    })).join("");
    $("#val-tiles").innerHTML = html;
    return `<div class="keys">${LAYOUT[kind].map(([, label, c]) => `<span style="--c:var(${c})">${label}</span>`).join("")}</div>`;
  };

  const check = liveRunner(async isLatest => {
    const value = input.value.trim().toUpperCase();
    const kind = kindNow(value);
    const keys = tiles(value, kind);
    const need = kind === "GSTIN" ? 15 : 10;
    if (value.length < need) {
      out.innerHTML = keys + `<p class="result-reason">${value ? `${need - value.length} more characters for a ${kind}.` : "The check runs on this computer as you type."}</p>`;
      return;
    }
    const d = await api("/api/validate", { kind, value });
    if (!isLatest()) return;
    out.innerHTML = keys + `
      <div class="result-line" style="margin-top:18px">
        <span class="tag ${d.valid ? "ok" : "bad"}">${d.valid ? "Valid" : "Not valid"} ${esc(d.kind)}</span>
        ${d.entity_type ? `<span class="tag">${esc(d.entity_type)}</span>` : ""}
        ${d.state_name ? `<span class="tag">${esc(d.state_name)}</span>` : ""}
        ${d.embedded_pan ? `<span class="tag mono">PAN ${esc(d.embedded_pan)}</span>` : ""}
      </div>
      <p class="result-reason">${esc(d.reason)}</p>`;
  }, message => { out.innerHTML = `<div class="alert" role="alert">${esc(message)}</div>`; });

  form.addEventListener("input", e => {
    if (e.target === input) input.value = input.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    check();
  });
  form.addEventListener("submit", e => { e.preventDefault(); check.now(); });
  check.now();
}
