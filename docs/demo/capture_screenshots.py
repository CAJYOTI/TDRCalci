"""Chalti hui app se annotated screenshots leta hai (clean browser profile, headless Chrome).

    .venv/Scripts/python.exe docs/demo/capture_screenshots.py

Apna server port 8770 par chalata hai aur band karta hai. Rule sync check live portals ko
padhta hai, isliye internet chahiye; staged sync file baad mein waisi hi wapas rakh di jati hai.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHOTS = HERE / "screenshots"
STAGED = ROOT / "tds_calci" / "rules" / "pending_sync.json"
APP_PORT, CDP_PORT = 8770, 9333
BASE = f"http://127.0.0.1:{APP_PORT}"
CHROMES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
]

# Page par hi numbered boxes banata hai, taaki annotation hamesha sahi element par rahe.
ANNOTATE_JS = """
((marks) => {
  document.querySelectorAll('.demo-mark').forEach(e => e.remove());
  const host = document.querySelector('dialog[open]') || document.body;
  const missing = [];
  marks.forEach(([n, selector]) => {
    const el = document.querySelector(selector);
    if (!el || !el.getBoundingClientRect().width) { missing.push(selector); return; }
    const r = el.getBoundingClientRect();
    const fixed = host !== document.body || getComputedStyle(el).position === 'fixed';
    const x = r.left + (fixed ? 0 : scrollX), y = r.top + (fixed ? 0 : scrollY);
    const box = document.createElement('div');
    box.className = 'demo-mark';
    const max = document.documentElement.clientWidth;
    const left = Math.max(2, x - 5), right = Math.min(max - 2, x + r.width + 5);
    box.style.cssText = `box-sizing:border-box;position:${fixed ? 'fixed' : 'absolute'};left:${left}px;top:${y - 5}px;width:${right - left}px;` +
      `height:${r.height + 10}px;border:3px solid #e0115f;border-radius:10px;z-index:999;pointer-events:none`;
    const badge = document.createElement('span');
    badge.textContent = n;
    badge.style.cssText = `position:absolute;left:${left < 16 ? 2 : -15}px;` + 'top:-15px;width:30px;height:30px;border-radius:50%;' +
      'background:#e0115f;color:#fff;font:800 15px system-ui;display:grid;place-items:center;border:2px solid #fff';
    box.appendChild(badge);
    host.appendChild(box);
  });
  return missing;
})
"""

HELPERS_JS = """
window.demo = {
  set(id, value) { const e = document.getElementById(id); e.value = value;
    e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); },
  check(id, on) { const e = document.getElementById(id); if (e.checked !== on) e.click(); },
  wait(ms) { return new Promise(r => setTimeout(r, ms)); },
  async section(query) { document.getElementById('open-palette').click();
    const q = document.getElementById('palette-q'); q.value = query; q.dispatchEvent(new Event('input'));
    q.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true})); await this.wait(300); }
};
"""


class Page:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    def send(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv(timeout=90))
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]

    def js(self, code: str):
        r = self.send("Runtime.evaluate", expression=f"(async () => {{ {code} }})()",
                      awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"]["exception"].get("description", "page error"))
        return r["result"].get("value")

    def size(self, width: int, height: int, mobile: bool = False):
        self.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                  deviceScaleFactor=1, mobile=mobile)

    def open(self, tab: str):
        self.send("Page.navigate", url=f"{BASE}/?t={time.time()}#{tab}")
        time.sleep(2.2)
        self.js(HELPERS_JS + "return 1")

    def shot(self, name: str, marks: list[tuple[int, str]], bottom: str | None = None, viewport_only: bool = False):
        time.sleep(1.1)
        self.js("window.scrollTo(0, 0); return 1")
        missing = self.js(f"return {ANNOTATE_JS.strip()}({json.dumps(marks)})")
        drawn = self.js("return document.querySelectorAll('.demo-mark').length")
        if missing != [] or drawn != len(marks):
            raise RuntimeError(f"{name}: drew {drawn} of {len(marks)} annotations; not found: {missing}")
        width, height = self.js("return [innerWidth, innerHeight]")
        if not viewport_only:
            target = bottom or "main"
            height = self.js(f"return Math.ceil(document.querySelector({json.dumps(target)})"
                             ".getBoundingClientRect().bottom + scrollY + 20)")
        # Sirf viewport wale shot par clip mat do: mobile emulation mein clip fixed bars ko galat naap deta hai.
        extra = {} if viewport_only else {"captureBeyondViewport": True,
                                          "clip": {"x": 0, "y": 0, "width": width, "height": height, "scale": 1}}
        data = self.send("Page.captureScreenshot", format="png", **extra)["data"]
        (SHOTS / f"{name}.png").write_bytes(base64.b64decode(data))
        print("saved", name)
        self.js("document.querySelectorAll('.demo-mark').forEach(e => e.remove()); return 1")


def wait_http(url: str, seconds: int = 30):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return r.read()
        except OSError:
            time.sleep(0.4)
    raise RuntimeError(f"not reachable: {url}")


def scenes(page: Page, downloads: Path):
    page.size(1280, 900)
    page.open("tds")
    page.js("await demo.section('194C'); demo.set('tds-date','2026-04-15'); demo.set('tds-amount','118000');"
            "demo.set('tds-gst','18000'); await demo.wait(900); return 1")
    print(" payment:", page.js("return document.getElementById('tds-figure').textContent"))
    page.shot("01-payment", [(1, "#section-picker"), (2, "#tds-amount"), (3, "#tds-gst"), (4, "#tds-figure"),
                             (5, "#ribbon"), (6, "#tds-legend"), (7, "#tds-threshold"), (8, "#tds-stage .actions")],
              bottom="#tds-stage")

    page.js("document.getElementById('open-palette').click(); const q=document.getElementById('palette-q');"
            "q.value='rent'; q.dispatchEvent(new Event('input')); await demo.wait(300); return 1")
    page.shot("02-search", [(1, "#palette-q"), (2, "#palette-list")], viewport_only=True)
    page.js("document.getElementById('palette').close(); return 1")

    page.js("demo.set('tds-gst','0'); demo.set('tds-amount','20000'); await demo.wait(900); return 1")
    print(" below threshold:", page.js("return document.getElementById('tds-verdict').innerText"))
    page.shot("03-below-threshold", [(1, "#tds-verdict"), (2, "#tds-threshold")], bottom="#tds-threshold")

    page.js("demo.set('tds-amount','50000'); demo.check('tds-pan', false); await demo.wait(900); return 1")
    print(" no PAN:", page.js("return [document.getElementById('tds-figure').textContent, document.getElementById('tds-verdict').innerText]"))
    page.shot("04-no-pan", [(1, "#tds-pan + i"), (2, "#tds-verdict"), (3, "#tds-figure")], bottom="#tds-details")

    page.js("demo.check('tds-pan', true); demo.set('tds-gst','18000'); demo.set('tds-amount','118000');"
            "await demo.wait(900); document.getElementById('tds-save').click(); await demo.wait(2800); return 1")
    page.shot("05-register", [(1, "#tds-save"), (2, "#register-table"), (3, "#register-export")], bottom="#register")

    page.open("salary")
    page.js("demo.set('sal-gross','1500000'); await demo.wait(900); return 1")
    print(" salary:", page.js("return document.getElementById('sal-regimes').innerText.replace(/\\n/g,' ')"))
    page.shot("06-salary", [(1, "#sal-gross"), (2, "#sal-range"), (3, "#sal-regimes"), (4, "#sal-detail .bars")])

    page.open("compliance")
    page.js("const v={'comp-tds':'50000','comp-deductible':'2026-04-10','comp-deduction':'2026-05-12',"
            "'comp-deposit':'2026-08-20','comp-ret-due':'2026-07-31','comp-ret-filed':'2026-08-25'};"
            "for (const k in v) demo.set(k, v[k]); await demo.wait(900); return 1")
    print(" interest:", page.js("return document.querySelector('#comp-out .figure').textContent"))
    page.shot("07-interest", [(1, "#comp-form"), (2, "#comp-out .figure"), (3, "#comp-out .timeline"), (4, "#comp-out .legend")])

    page.open("bulk")
    page.send("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
    node = page.send("DOM.querySelector", nodeId=page.send("DOM.getDocument")["root"]["nodeId"], selector="#bulk-file")
    page.send("DOM.setFileInputFiles", files=[str(HERE / "data" / "demo_register.xlsx")], nodeId=node["nodeId"])
    time.sleep(0.5)
    page.shot("08-bulk-ready", [(1, "#drop"), (2, "#bulk-btn"), (3, "#bulk-form .btn.quiet")])
    page.js("document.getElementById('bulk-btn').click(); await demo.wait(3000); return 1")
    print(" bulk:", page.js("return document.getElementById('bulk-out').innerText.replace(/\\n/g,' ')"))
    page.shot("09-bulk-result", [(1, "#bulk-out .figure"), (2, "#bulk-out .facts")])

    page.open("validate")
    page.js("demo.set('val-value','27AAPFU0939F1ZV'); await demo.wait(900); return 1")
    page.shot("10-id-check", [(1, "#val-form .segmented"), (2, "#val-value"), (3, "#val-tiles"), (4, "#val-out .result-line")])

    page.open("rules")
    page.js("demo.set('rules-q','rent'); await demo.wait(300); return 1")
    page.shot("11-rate-chart", [(1, "#rules-q"), (2, "#rules-table tbody tr:first-child"), (3, "#rules-table [data-use]")])

    page.open("sync")
    page.js("document.getElementById('sync-btn').click(); for (let i=0;i<120;i++){ await demo.wait(500);"
            "if (!document.getElementById('sync-btn').disabled) break; } return 1")
    print(" sync:", page.js("return document.querySelector('#sync-status .tag').textContent"))
    page.shot("12-rule-sync", [(1, "#sync-btn"), (2, "#sync-status"), (3, "#ai-form"), (4, "#ai-rule-text")])

    # AI step sirf tab jab .env wala model startup par pass hua ho. Approve kabhi nahi dabate.
    if page.js("return !document.getElementById('ai-analyze-btn').disabled"):
        circular = (HERE / "data" / "demo_circular_TEST.txt").read_text(encoding="utf-8")
        page.js(f"demo.set('ai-source-url', 'demo-test-only'); demo.set('ai-rule-text', {json.dumps(circular)});"
                "const b = document.getElementById('ai-analyze-btn'); b.click();"
                "for (let i = 0; i < 160; i++) { await demo.wait(500); if (!b.classList.contains('busy')) break; } return 1")
        summary = page.js("return document.getElementById('sync-status').innerText.slice(0, 220) + ' ' "
                          "+ document.getElementById('ai-err').textContent")
        print(" ai:", " ".join(summary.split()))
        page.shot("14-ai-result", [(1, "#sync-status .tag"), (2, "#sync-status .diff"), (3, "#approve-btn")])
    else:
        print(" ai: no model confirmed at startup, 14-ai-result not captured")

    # Narrow desktop viewport: wahi responsive layout, aur fixed bottom bar sahi naap mein aata hai.
    page.size(390, 844)
    page.open("tds")
    page.shot("13-phone", [(1, "#peek"), (2, ".bottom-nav")], viewport_only=True)


def main() -> int:
    chrome = next((c for c in CHROMES if c and Path(c).exists()), None)
    if not chrome:
        print("Chrome or Edge was not found.", file=sys.stderr)
        return 1
    SHOTS.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="tdscalci-demo-"))
    downloads = work / "downloads"
    downloads.mkdir()
    staged_before = STAGED.read_bytes() if STAGED.exists() else None
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tds_calci.api.app:app", "--port", str(APP_PORT)],
                              cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    browser = None
    try:
        wait_http(f"{BASE}/api/about")
        browser = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                                    f"--remote-debugging-port={CDP_PORT}", f"--user-data-dir={work / 'profile'}",
                                    "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        targets = json.loads(wait_http(f"http://127.0.0.1:{CDP_PORT}/json/list"))
        socket_url = next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page")
        with connect(socket_url, max_size=None) as ws:
            page = Page(ws)
            page.send("Page.enable")
            page.send("Page.addScriptToEvaluateOnNewDocument",
                      source="try { localStorage.setItem('tdscalci-theme', 'daylight') } catch (e) {}")
            scenes(page, downloads)
            page.send("Browser.close")
        print("downloaded:", [p.name for p in downloads.iterdir()])
    finally:
        for proc in (browser, server):
            if proc and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)
        if staged_before is not None:
            STAGED.write_bytes(staged_before)
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
