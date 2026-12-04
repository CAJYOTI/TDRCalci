// Live rule sync aur AI circular analyzer. Rules sirf approve karne par badalte hain.

import { $, $$, api, esc, setBusy, setError, toast } from "./core.js";

const statusEl = () => $("#sync-status");
const aiError = () => $("#ai-err");

const connection = () => ({
  base_url: $("#ai-base-url").value.trim(),
  api_key: $("#ai-api-key").value.trim()
});

function showAI(ai) {
  const ok = Boolean(ai?.confirmed);
  $("#ai-badge").textContent = ok ? ai.model : "no model confirmed";
  $("#ai-analyze-btn").disabled = !ok;
  const startup = ai?.startup;
  // .env se test hua ho to uska URL aur fetch kiye models screen par bhar do.
  if (startup && startup.state !== "not_run" && startup.state !== "not_configured") {
    if (ai.base_url) $("#ai-base-url").value = ai.base_url;
    $("#ai-api-key").placeholder = "Using the key from .env";
    if (ai.models?.length) {
      $("#ai-model-select").innerHTML = ai.models.map(m => `<option value="${esc(m)}"${m === ai.model ? " selected" : ""}>${esc(m)}</option>`).join("");
      $("#ai-model-step").hidden = false;
    }
  }
  if (!ok && startup && (startup.state === "testing" || startup.state === "failed")) {
    const testing = startup.state === "testing";
    $("#ai-badge").textContent = testing ? "testing" : "startup test failed";
    $("#ai-conn-status").innerHTML = `<span class="tag ${testing ? "warn" : "bad"}">${testing ? "Testing the key from .env" : "Startup test failed"}</span> ${esc(startup.detail)}`;
    return;
  }
  $("#ai-conn-status").innerHTML = ok
    ? `<span class="tag ${ai.source === "env" ? "warn" : "ok"}">${ai.source === "env" ? "From environment, not tested" : startup?.state === "ok" ? "Tested at startup" : "Confirmed"}</span> <span class="mono">${esc(ai.model)} at ${esc(ai.base_url)}</span>`
    : `<span class="tag warn">Not confirmed</span> Fetch models and confirm one to enable analysis.`;
}

function render(staged, verifiedAt) {
  const approve = $("#approve-btn");
  if (!staged) {
    approve.hidden = true;
    statusEl().innerHTML = `<span class="tag ok">Rules last verified ${esc(String(verifiedAt).slice(0, 10))}</span>`;
    return;
  }
  approve.hidden = staged.status !== "changes_detected";
  const ok = staged.status === "up_to_date" || staged.status === "applied";
  const rows = (staged.sources || []).map(s => `
    <tr><td>${esc(s.name)}</td>
        <td><span class="tag ${s.status === "ok" ? "ok" : "bad"}">${esc(s.status)}</span></td>
        <td class="mono">${esc(s.signals ? (s.signals.last_reviewed_on_portal || "No review date") : s.error)}</td></tr>`).join("");
  const diffs = (staged.proposed_changes || []).map(c => `
    <div class="diff"><b class="mono">${esc(c.path)}</b>: ${esc(c.old_value)} → <strong>${esc(c.new_value)}</strong><span>${esc(c.reason)}</span></div>`).join("");
  const rejected = (staged.rejected_changes || []).map(c => `
    <div class="diff">Rejected, not staged: <b class="mono">${esc(c.path)}</b> to ${esc(c.new_value)}<span>${esc(c.error)}</span></div>`).join("");
  const notes = (staged.ai_notes || []).map(n => `<p class="lede" style="margin:8px 0 0">${esc(n)}</p>`).join("");
  statusEl().innerHTML = `
    <span class="tag ${ok ? "ok" : "warn"}">${esc(String(staged.status).replace(/_/g, " "))}</span>
    <span class="tag">Checked ${esc(new Date(staged.checked_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }))}</span>
    ${diffs}${rejected}${notes}
    ${rows ? `<div class="scroll-x"><table><thead><tr><th>Source</th><th>Status</th><th>Portal note</th></tr></thead><tbody>${rows}</tbody></table></div>` : ""}`;
}

async function loadStatus() {
  try {
    const d = await api("/api/sync/status");
    showAI(d.ai_status);
    render(d.staged, d.last_verified_at);
    // Startup test abhi chal raha ho to thodi der baad dobara dekho.
    if (d.ai_status?.startup?.state === "testing") setTimeout(loadStatus, 3000);
  } catch (err) {
    statusEl().innerHTML = `<div class="alert">${esc(err.message)}</div>`;
  }
}

// Ek button action: busy state + error dikhana, ek hi jagah.
async function withButton(btn, errorEl, task) {
  setError(errorEl, "");
  setBusy(btn, true);
  try { await task(); }
  catch (err) { setError(errorEl, err.message); }
  finally {
    setBusy(btn, false);
    if (btn.id === "ai-analyze-btn") loadStatus();
  }
}

export function initSync(sources) {
  $("#sources-list").innerHTML = sources.map(s =>
    `<li><a href="${/^https?:\/\//i.test(s.url) ? esc(s.url) : "#"}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a></li>`).join("");

  const reset = () => { $("#ai-model-step").hidden = true; showAI({ confirmed: false }); };
  $$("[data-preset]").forEach(b => b.addEventListener("click", () => { $("#ai-base-url").value = b.dataset.preset; reset(); }));
  $("#ai-base-url").addEventListener("input", reset);

  $("#sync-btn").addEventListener("click", e => {
    const btn = e.currentTarget;
    setBusy(btn, true);
    statusEl().innerHTML = `<p class="lede">Reading the official portals…</p>`;
    api("/api/sync/check", { use_ai: $("#sync-use-ai").checked })
      .then(d => render(d, d.checked_at))
      .catch(err => { statusEl().innerHTML = `<div class="alert">${esc(err.message)}</div>`; })
      .finally(() => setBusy(btn, false));
  });

  $("#approve-btn").addEventListener("click", async e => {
    if (!confirm("Apply the staged changes to the active rule table?")) return;
    const btn = e.currentTarget;
    setBusy(btn, true);
    try {
      await api("/api/sync/approve", {});
      toast("Changes applied. Reload to use the new rules.");
      await loadStatus();
    } catch (err) {
      toast(err.message);
    } finally {
      setBusy(btn, false);
    }
  });

  $("#ai-form").addEventListener("submit", e => {
    e.preventDefault();
    withButton($("#ai-fetch"), aiError(), async () => {
      const d = await api("/api/ai/models", connection());
      $("#ai-model-select").innerHTML = d.models.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join("");
      $("#ai-model-step").hidden = false;
      $("#ai-conn-status").innerHTML = `<span class="tag ok">${d.models.length} models found</span> Choose one and confirm it.`;
    });
  });

  $("#ai-ping").addEventListener("click", e => withButton(e.currentTarget, aiError(), async () => {
    const d = await api("/api/ai/ping", { ...connection(), model: $("#ai-model-select").value });
    showAI({ confirmed: true, model: d.model, base_url: d.base_url });
  }));

  $("#ai-analyze-btn").addEventListener("click", e => withButton(e.currentTarget, aiError(), async () => {
    const d = await api("/api/sync/analyze", {
      text: $("#ai-rule-text").value.trim(),
      source_url: $("#ai-source-url").value.trim() || "manual-input"
    });
    render(d, d.checked_at);
    toast("Analysis finished. Read the result under the portal check.");
  }));

  loadStatus();
}
