import json
from pathlib import Path

import httpx
import pytest

from tds_calci.rules.store import DEFAULT_RULE_FILE, RuleStore
from tds_calci.sync import ai_rule_analyzer as ai
from tds_calci.sync.web_sync import analyze_and_stage_text, approve_staged_updates, check_web_updates


@pytest.fixture
def confirmed_ai():
    ai.reset_ai_connection()
    ai._STATE.confirmed, ai._STATE.model, ai._STATE.base_url = True, "test-model", "http://test.invalid/v1"
    yield
    ai.reset_ai_connection()


def _store(tmp_path: Path) -> RuleStore:
    copy = tmp_path / "rules.json"
    copy.write_text(DEFAULT_RULE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    return RuleStore(copy)


def _model_says(content: str) -> httpx.MockTransport:
    return httpx.MockTransport(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": content}}]}))


@pytest.mark.parametrize("value", ["three percent", -1, 250, None, True, {"a": 1}])
def test_unsafe_ai_values_are_rejected_not_staged(tmp_path, confirmed_ai, value):
    content = json.dumps({"proposed_changes": [{"path": "sections[code=393(1)-6(i)].rates.other", "new_value": value}]})
    report = analyze_and_stage_text("test circular text", store=_store(tmp_path),
                                    staged_path=tmp_path / "p.json", transport=_model_says(content))
    assert report["proposed_changes"] == []
    assert report["status"] == "needs_review"


def test_approve_refuses_a_tampered_staged_file(tmp_path):
    store, staged = _store(tmp_path), tmp_path / "p.json"
    before = store.rule_file.read_text(encoding="utf-8")
    staged.write_text(json.dumps({"proposed_changes": [
        {"path": "sections[code=393(1)-6(i)].rates.other", "new_value": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        approve_staged_updates(store=store, staged_path=staged)
    assert store.rule_file.read_text(encoding="utf-8") == before


def test_non_json_model_reply_is_a_clear_error(tmp_path, confirmed_ai):
    with pytest.raises(ValueError, match="did not return the expected JSON"):
        analyze_and_stage_text("test circular text", store=_store(tmp_path),
                               staged_path=tmp_path / "p.json", transport=_model_says(""))


def test_one_unreachable_source_is_not_reported_up_to_date(tmp_path):
    def handler(request):
        if "6105954" in str(request.url):
            raise httpx.ConnectError("unreachable")
        if "headless-delivery" in str(request.url):
            return httpx.Response(200, json={"contentFields": []})
        return httpx.Response(200, text="<p>no rates here</p>")

    report = check_web_updates(store=_store(tmp_path), staged_path=tmp_path / "p.json",
                               transport=httpx.MockTransport(handler))
    assert report["status"] == "incomplete"


def test_local_endpoints_get_a_longer_timeout():
    assert ai.request_timeout("http://localhost:11434/v1", 30) == ai.LOCAL_TIMEOUT_SECONDS
    assert ai.request_timeout("https://api.openai.com/v1", 30) == 30


def test_corrupt_workbook_is_a_400_and_cli_errors_are_clean(capsys):
    from fastapi.testclient import TestClient

    from tds_calci.api.app import app
    from tds_calci.cli import main

    r = TestClient(app).post("/api/bulk/excel", files={"file": ("x.xlsx", b"not excel")})
    assert r.status_code == 400
    assert "not a readable" in r.json()["detail"]
    assert main(["tds", "--section", "194J", "--amount", "100"]) == 2
    assert capsys.readouterr().err.startswith("error: Ambiguous section")


def test_env_file_skips_blank_placeholders(tmp_path, monkeypatch):
    from tds_calci.env import load_env_file

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    env = tmp_path / ".env"
    env.write_text("# c\nLLM_API_KEY=test-only-value\nLLM_BASE_URL=\n", encoding="utf-8")
    assert load_env_file(env) == ["LLM_API_KEY"]
    monkeypatch.delenv("LLM_API_KEY")


@pytest.mark.parametrize("status,state", [(200, "ok"), (401, "failed")])
def test_startup_check_fetches_and_pings(monkeypatch, status, state):
    monkeypatch.setenv("LLM_API_KEY", "test-only-value")
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    def handler(request):
        if status != 200:
            return httpx.Response(status)
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "text-embedding-x"}, {"id": "gpt-4o-mini"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})

    ai.reset_ai_connection()
    result = ai.startup_check(transport=httpx.MockTransport(handler))
    assert result["state"] == state
    assert "test-only-value" not in json.dumps(ai.get_ai_status())
    assert ai.get_ai_status()["confirmed"] is (state == "ok")
    ai.reset_ai_connection()


def test_startup_check_without_settings(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    ai.reset_ai_connection()
    assert ai.startup_check()["state"] == "not_configured"
    ai.reset_ai_connection()


def test_saved_key_is_never_sent_to_another_host(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-only-value")
    monkeypatch.setenv("LLM_BASE_URL", "https://configured.invalid/v1")
    seen = {}

    def handler(request):
        seen[request.url.host] = request.headers.get("authorization")
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "m"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})

    ai.reset_ai_connection()
    transport = httpx.MockTransport(handler)
    ai.fetch_ai_models("https://configured.invalid/v1", transport=transport)
    ai.ping_and_confirm_model("https://other.invalid/v1", "m", transport=transport)
    ai.fetch_ai_models("https://third.invalid/v1", transport=transport)
    assert seen["configured.invalid"] == "Bearer test-only-value"
    assert seen["other.invalid"] is None and seen["third.invalid"] is None
    ai.reset_ai_connection()
