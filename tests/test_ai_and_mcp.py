import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from tds_calci.api.app import app
from tds_calci.engine.tds import calculate_tds
from tds_calci.mcp_server import handle_jsonrpc_message
from tds_calci.rules.store import DEFAULT_RULE_FILE, RuleStore
from tds_calci.sync.ai_rule_analyzer import (
    fetch_ai_models,
    get_ai_status,
    ping_and_confirm_model,
    reset_ai_connection,
)
from tds_calci.sync.web_sync import analyze_and_stage_text, approve_staged_updates


def test_ai_connection_handshake_local_and_analysis(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    reset_ai_connection()

    rule_copy = tmp_path / "rules.json"
    rule_copy.write_text(DEFAULT_RULE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    staged_copy = tmp_path / "pending.json"
    store = RuleStore(rule_copy)

    def fake_local_ollama(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "llama3.2:latest"}, {"id": "qwen2.5:7b"}]})
        body = json.loads(request.content.decode("utf-8"))
        if body["messages"][0]["content"] == "Reply with OK":
            return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})
        content = json.dumps(
            {
                "proposed_changes": [
                    {
                        "path": "sections[code=393(1)-6(i)].rates.other",
                        "new_value": 1.5,
                        "reason": "CBDT Notification: contractor rate reduced to 1.5%.",
                        "confidence": 0.95,
                    }
                ]
            }
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    transport = httpx.MockTransport(fake_local_ollama)

    # Step 1: Check & fetch models from local endpoint (no API key required)
    models_res = fetch_ai_models("http://localhost:11434/v1", api_key="", transport=transport)
    assert models_res["live"] is True
    assert "llama3.2:latest" in models_res["models"]
    assert get_ai_status()["confirmed"] is False

    # Step 2: Ping & confirm selected model
    ping_res = ping_and_confirm_model("http://localhost:11434/v1", "llama3.2:latest", transport=transport)
    assert ping_res["confirmed"] is True
    assert get_ai_status()["model"] == "llama3.2:latest"

    # Step 3: Analyze & stage rule diff using confirmed model
    report = analyze_and_stage_text(
        "CBDT notifies contractor TDS under Section 393(1) Sl. 6(i) reduced to 1.5%.",
        source_url="https://www.incometax.gov.in/notification-test",
        store=store,
        staged_path=staged_copy,
        transport=transport,
    )
    assert report["status"] == "changes_detected"
    assert report["proposed_changes"][0]["new_value"] == 1.5

    approve_staged_updates(store=store, staged_path=staged_copy)
    assert calculate_tds("393(1)-6(i)", 100000, payee_type="other", store=store).tds_amount == 1500.0
    reset_ai_connection()


def test_mcp_server_initialize_list_and_call():
    init_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp["result"]["serverInfo"]["name"] == "tdscalci-mcp"

    list_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert {
        "calculate_tds",
        "calculate_salary_tds",
        "calculate_compliance",
        "validate_tax_id",
        "ai_fetch_models",
        "ai_ping_and_confirm",
        "sync_check_rules",
        "sync_analyze_text",
        "sync_approve_rules",
    }.issubset(tool_names)

    call_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "calculate_tds", "arguments": {"section": "194C", "amount": 100000}},
        }
    )
    data = json.loads(call_resp["result"]["content"][0]["text"])
    assert data["tds_amount"] == 2000.0


def test_api_sync_analyze_requires_confirmation(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    reset_ai_connection()
    client = TestClient(app)
    r_status = client.get("/api/ai/status")
    assert r_status.status_code == 200
    assert r_status.json()["confirmed"] is False

    r = client.post("/api/sync/analyze", json={"text": "Sample CBDT circular text for testing."})
    assert r.status_code == 503
    assert "not confirmed" in r.json()["detail"].lower()
