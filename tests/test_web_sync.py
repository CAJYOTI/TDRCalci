import json
from pathlib import Path

import httpx

from tds_calci.rules.store import DEFAULT_RULE_FILE, RuleStore
from tds_calci.sync.web_sync import approve_staged_updates, check_web_updates


def test_web_sync_stages_and_approves_changes(tmp_path: Path):
    rule_copy = tmp_path / "rules.json"
    rule_copy.write_text(DEFAULT_RULE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    staged_copy = tmp_path / "pending.json"
    store = RuleStore(rule_copy)

    fake_html = """
    <html><body>
      <p>Last reviewed and updated on : 03-Dec-2026</p>
      <p>Section 393 and Section 398(3)(a)(i): 1.25% per month for failure to deduct.</p>
      <p>Section 398(3)(a)(ii): 1.5% per month for failure to deposit.</p>
    </body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=fake_html)

    transport = httpx.MockTransport(handler)
    report = check_web_updates(store=store, staged_path=staged_copy, transport=transport)
    assert report["status"] == "changes_detected"
    assert len(report["proposed_changes"]) >= 1
    assert store.compliance_rules["interest_failure_to_deduct_pct_per_month"] == 1.0

    applied = approve_staged_updates(store=store, staged_path=staged_copy)
    assert applied["applied_count"] >= 1
    assert store.compliance_rules["interest_failure_to_deduct_pct_per_month"] == 1.25
    assert json.loads(staged_copy.read_text(encoding="utf-8"))["status"] == "applied"
