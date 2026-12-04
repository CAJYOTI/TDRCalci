"""Live web rule-sync module: fetches official Income Tax portals, diffs rules, and stages updates."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup

from tds_calci.rules.store import RULES_DIR, RuleStore, get_default_store

STAGED_FILE = RULES_DIR / "pending_sync.json"

OFFICIAL_SOURCES = [
    {
        "id": "itd_faq",
        "name": "Income Tax Department - Tax Payments FAQ (IT Act 2025)",
        "url": "https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/tax-payments-faq",
        "format": "html",
    },
    {
        "id": "itd_tax_rates",
        "name": "Income Tax India - Tax Rates (AY 2025-26 & 2026-27)",
        "url": "https://www.incometaxindia.gov.in/o/headless-delivery/v1.0/sites/20117/structured-contents/by-key/6105992?restrictFields=actions",
        "format": "liferay_json",
    },
    {
        "id": "itd_withholding_rates",
        "name": "Income Tax India - Withholding Tax Rates",
        "url": "https://www.incometaxindia.gov.in/o/headless-delivery/v1.0/sites/20117/structured-contents/by-key/6105954?restrictFields=actions",
        "format": "liferay_json",
    },
]

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
)


def _extract_signals_from_html(html: str) -> dict[str, Any]:
    """Parse official portal HTML for last-reviewed dates, sections, and rate/interest signals."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    reviewed_match = re.search(
        r"Last reviewed and updated on\s*:\s*([0-9]{2}-[A-Za-z]{3}-[0-9]{4})",
        text,
        re.IGNORECASE,
    )
    sections_found = sorted(set(re.findall(r"Section\s+(39[2-8]|40[4-8]|42[4-7])", text)))

    interest_ded_match = re.search(
        r"(?:failure to deduct|deduct[^.]{0,60}?)\s*(\d+(?:\.\d+)?)\s*%\s*per month|(\d+(?:\.\d+)?)\s*%\s*per month[^.]{0,80}?deduct",
        text,
        re.IGNORECASE,
    )
    interest_dep_match = re.search(
        r"(?:failure to deposit|after deduction[^.]{0,60}?)\s*(\d+(?:\.\d+)?)\s*%\s*per month",
        text,
        re.IGNORECASE,
    )

    ded_val = None
    if interest_ded_match:
        ded_val = float(interest_ded_match.group(1) or interest_ded_match.group(2))

    return {
        "last_reviewed_on_portal": reviewed_match.group(1) if reviewed_match else None,
        "sections_mentioned": sections_found,
        "interest_deduct_pct_detected": ded_val,
        "interest_deposit_pct_detected": float(interest_dep_match.group(1)) if interest_dep_match else None,
        "content_length": len(text),
    }


def check_web_updates(
    *,
    store: RuleStore | None = None,
    staged_path: Path | None = None,
    timeout_seconds: float = 15.0,
    transport: httpx.BaseTransport | None = None,
    use_ai: bool = False,
) -> dict[str, Any]:
    """Fetch official tax portals, compare against active rules, and stage any detected diffs."""
    from tds_calci.sync.ai_rule_analyzer import analyze_rule_text_with_ai

    active_store = store or get_default_store()
    out_path = staged_path or STAGED_FILE
    checked_at = datetime.now(timezone.utc).isoformat()

    source_reports: list[dict[str, Any]] = []
    proposed_changes: list[dict[str, Any]] = []
    ai_notes: list[str] = []
    rejected_changes: list[dict[str, Any]] = []

    headers = {"User-Agent": BROWSER_USER_AGENT}
    with httpx.Client(timeout=timeout_seconds, follow_redirects=True, transport=transport) as client:
        for src in OFFICIAL_SOURCES:
            try:
                req_headers = dict(headers)
                if src.get("format") == "liferay_json":
                    req_headers["Accept"] = "application/json"
                resp = client.get(src["url"], headers=req_headers)
                resp.raise_for_status()

                if src.get("format") == "liferay_json":
                    api_data = resp.json()
                    html_body = next(
                        (
                            f["contentFieldValue"]["data"]
                            for f in api_data.get("contentFields", [])
                            if f.get("name") == "documentContent"
                        ),
                        "",
                    )
                    signals = _extract_signals_from_html(html_body)
                    if not signals.get("last_reviewed_on_portal") and api_data.get("dateModified"):
                        signals["last_reviewed_on_portal"] = str(api_data["dateModified"])[:10]
                    signals["document_title"] = api_data.get("title")
                else:
                    html_body = resp.text
                    signals = _extract_signals_from_html(html_body)

                source_reports.append(
                    {
                        "id": src["id"],
                        "name": src["name"],
                        "url": src["url"],
                        "status": "ok",
                        "http_status": resp.status_code,
                        "signals": signals,
                    }
                )

                comp = active_store.compliance_rules
                ded_det = signals.get("interest_deduct_pct_detected")
                if ded_det is not None and ded_det != comp["interest_failure_to_deduct_pct_per_month"]:
                    proposed_changes.append(
                        {
                            "path": "compliance_rules.interest_failure_to_deduct_pct_per_month",
                            "old_value": comp["interest_failure_to_deduct_pct_per_month"],
                            "new_value": ded_det,
                            "source_url": src["url"],
                            "reason": "Detected updated late-deduction interest rate on official portal.",
                        }
                    )
                dep_det = signals.get("interest_deposit_pct_detected")
                if dep_det is not None and dep_det != comp["interest_failure_to_deposit_pct_per_month"]:
                    proposed_changes.append(
                        {
                            "path": "compliance_rules.interest_failure_to_deposit_pct_per_month",
                            "old_value": comp["interest_failure_to_deposit_pct_per_month"],
                            "new_value": dep_det,
                            "source_url": src["url"],
                            "reason": "Detected updated late-deposit interest rate on official portal.",
                        }
                    )

                if use_ai:
                    try:
                        plain_text = BeautifulSoup(html_body, "html.parser").get_text(" ", strip=True)
                        ai_res = analyze_rule_text_with_ai(plain_text, src["url"], store=active_store)
                        proposed_changes.extend(ai_res["proposed_changes"])
                        rejected_changes.extend(ai_res["rejected_changes"])
                        ai_notes.append(
                            f"AI ({ai_res['model']}) scanned {src['id']}: {len(ai_res['proposed_changes'])} diff(s)."
                        )
                    except Exception as ai_exc:
                        ai_notes.append(f"AI skipped for {src['id']}: {ai_exc}")
            except Exception as exc:
                source_reports.append(
                    {
                        "id": src["id"],
                        "name": src["name"],
                        "url": src["url"],
                        "status": "error",
                        "error": str(exc),
                    }
                )

    all_failed = all(r["status"] == "error" for r in source_reports)
    any_failed = any(r["status"] == "error" for r in source_reports)
    if all_failed:
        status = "error"
    elif proposed_changes:
        status = "changes_detected"
    elif rejected_changes:
        status = "needs_review"
    else:
        status = "incomplete" if any_failed else "up_to_date"

    payload = {
        "checked_at": checked_at,
        "status": status,
        "tax_year": active_store.tax_year,
        "proposed_changes": proposed_changes,
        "rejected_changes": rejected_changes,
        "ai_notes": ai_notes,
        "sources": source_reports,
    }
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return payload


def analyze_and_stage_text(
    text: str,
    source_url: str = "manual-input",
    *,
    store: RuleStore | None = None,
    staged_path: Path | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Run AI analyzer on arbitrary circular/amendment text and stage validated changes."""
    from tds_calci.sync.ai_rule_analyzer import analyze_rule_text_with_ai

    active_store = store or get_default_store()
    out_path = staged_path or STAGED_FILE
    checked_at = datetime.now(timezone.utc).isoformat()

    ai_res = analyze_rule_text_with_ai(text, source_url, store=active_store, transport=transport)
    proposed = ai_res["proposed_changes"]
    payload = {
        "checked_at": checked_at,
        "status": "changes_detected" if proposed else ("needs_review" if ai_res["rejected_changes"] else "up_to_date"),
        "tax_year": active_store.tax_year,
        "proposed_changes": proposed,
        "rejected_changes": ai_res["rejected_changes"],
        "ai_notes": [f"Analyzed with {ai_res['model']}: {len(proposed)} valid diff(s)."],
        "sources": [{"id": "manual_ai", "name": f"AI Circular Analysis ({ai_res['model']})", "url": source_url, "status": "ok"}],
    }
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return payload


def get_staged_updates(staged_path: Path | None = None) -> dict[str, Any] | None:
    """Return the latest staged sync report, if any."""
    path = staged_path or STAGED_FILE
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _set_nested(root: dict[str, Any], dotted_path: str, value: Any) -> None:
    parts = dotted_path.split(".")
    cur: Any = root
    for part in parts[:-1]:
        if "[" in part and part.endswith("]"):
            key, expr = part[:-1].split("[", 1)
            cur = cur[key]
            if "=" in expr:
                field, val = expr.split("=", 1)
                cur = next(item for item in cur if str(item.get(field)) == val)
            else:
                cur = cur[int(expr)]
        else:
            cur = cur[part]
    cur[parts[-1]] = value


def approve_staged_updates(
    *,
    store: RuleStore | None = None,
    staged_path: Path | None = None,
) -> dict[str, Any]:
    """Apply staged rule changes to the active rule store after user approval."""
    active_store = store or get_default_store()
    path = staged_path or STAGED_FILE
    staged = get_staged_updates(path)
    if not staged:
        raise FileNotFoundError("No staged sync report found. Run check_web_updates first.")

    changes = staged.get("proposed_changes", [])
    updated = json.loads(json.dumps(active_store.raw))
    from tds_calci.sync.ai_rule_analyzer import _get_nested, validate_change

    # Staged file disk par hai, isliye apply se pehle dobara jaanch.
    for ch in changes:
        try:
            validate_change(ch["path"], _get_nested(updated, ch["path"]), ch["new_value"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"Staged path {ch['path']!r} does not exist in the rule table.") from exc
        _set_nested(updated, ch["path"], ch["new_value"])

    updated["last_verified_at"] = datetime.now(timezone.utc).isoformat()
    active_store.save(updated)

    staged["status"] = "applied"
    staged["applied_at"] = updated["last_verified_at"]
    with path.open("w", encoding="utf-8") as fh:
        json.dump(staged, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    return {"applied_count": len(changes), "last_verified_at": updated["last_verified_at"]}
