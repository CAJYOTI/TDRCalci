// Entry point: theme, hash router aur saare modules ko jodta hai.

import { $, $$, api, esc, initTheme, initAmountWords, reducedMotion, setError } from "./core.js";
import { initPalette, initRateChart } from "./rules.js";
import { initTDS, selectSection, updatePeek } from "./tds.js";
import { initRegister } from "./register.js";
import { initSalary } from "./salary.js";
import { initCompliance } from "./compliance.js";
import { initBulk, initValidator } from "./tools.js";
import { initSync } from "./sync.js";

const PAGES = {
  tds: ["TDS on a payment", "Section 393 of the Income-tax Act, 2025. The result updates as you type."],
  salary: ["Salary TDS", "Section 392. Both regimes side by side, so the cheaper one is obvious."],
  compliance: ["Interest and late fee", "Deposit due date, interest for delay and the fee for a late return."],
  bulk: ["Bulk Excel register", "Calculate a whole vendor register in one upload."],
  validate: ["PAN, TAN and GSTIN check", "Format, holder type, state code and GSTIN checksum."],
  rules: ["Rate chart", "Every rate and threshold in the active rule table, with its official source."],
  sync: ["Rule sync", "Check official portals and approve any change before it takes effect."]
};

let current = null;

function moveInk() {
  const link = $(`.tabs a[data-tab="${current}"]`), ink = $("#tab-ink");
  if (!link || !link.offsetWidth) return;
  ink.style.width = `${link.offsetWidth}px`;
  ink.style.transform = `translateX(${link.offsetLeft}px)`;
}

function show(tab) {
  current = tab;
  document.body.dataset.tab = tab;
  $$(".panel").forEach(p => { p.hidden = p.id !== `panel-${tab}`; });
  $$("[data-tab]").forEach(a => {
    if (a.dataset.tab === tab) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const [title, desc] = PAGES[tab];
  $("#page-title").textContent = title;
  $("#page-desc").textContent = desc;
  document.title = `${title} | TDSCalci`;
  moveInk();
  updatePeek();
}

function route() {
  const wanted = location.hash.slice(1);
  if (wanted === "main") return; // skip link, tab nahi badalna
  const tab = PAGES[wanted] ? wanted : "tds";
  if (tab === current) return;
  const first = current === null;
  if (!first && document.startViewTransition && !reducedMotion() && !document.hidden) {
    const transition = document.startViewTransition(() => show(tab));
    // Tez tab badalne par browser purana transition skip karta hai; wo error nahi hai.
    [transition.ready, transition.finished].forEach(p => p.catch(() => {}));
  } else {
    show(tab);
  }
  if (!first) window.scrollTo({ top: 0 });
}

// Rate chart ya palette se section chuna: payments tab par le jao.
function useSection(code) {
  selectSection(code);
  if (current !== "tds") location.hash = "tds";
}

async function boot() {
  initTheme();
  initAmountWords();
  initRegister();
  window.addEventListener("hashchange", route);
  window.addEventListener("resize", moveInk);
  route();
  document.fonts?.ready.then(moveInk);

  initSalary();
  initCompliance();
  initBulk();
  initValidator();

  try {
    const data = await api("/api/sections");
    $("#meta-badge").textContent = `Tax year ${data.tax_year}, ${data.sections.length} rules`;
    $("#foot-meta").textContent = `${data.act}. Rules verified ${String(data.last_verified_at).slice(0, 10)}.`;
    initPalette(data.sections, useSection);
    initRateChart(data.sections, useSection);
    initTDS(data.sections);
    initSync(data.sources);
  } catch (err) {
    $("#meta-badge").textContent = "Rules unavailable";
    $("#section-picker .picker-text").textContent = "Rules could not be loaded";
    setError($("#tds-err"), `${err.message} Reload the page once the server is running.`);
  }
}

boot();
