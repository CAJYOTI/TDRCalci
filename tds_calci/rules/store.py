"""Versioned TDS rule store with Income-tax Act, 2025 & legacy 1961 cross-references."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RULES_DIR = Path(__file__).resolve().parent
DEFAULT_RULE_FILE = RULES_DIR / "ty_2026_27.json"


class RuleStore:
    """Loads, queries, and persists versioned TDS rule tables."""

    def __init__(self, rule_file: Path | str | None = None) -> None:
        self.rule_file = Path(rule_file) if rule_file else DEFAULT_RULE_FILE
        self._data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.rule_file.exists():
            raise FileNotFoundError(f"Rule file not found: {self.rule_file}")
        with self.rule_file.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def reload(self) -> None:
        """Reload rules from disk."""
        self._data = self._load()

    def save(self, data: dict[str, Any] | None = None) -> None:
        """Persist updated rules to disk."""
        payload = data if data is not None else self._data
        with self.rule_file.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        self._data = payload

    @property
    def raw(self) -> dict[str, Any]:
        return self._data

    @property
    def tax_year(self) -> str:
        return self._data["tax_year"]

    @property
    def act(self) -> str:
        return self._data["act"]

    @property
    def sections(self) -> list[dict[str, Any]]:
        return self._data["sections"]

    @property
    def no_pan_rule(self) -> dict[str, Any]:
        return self._data["no_pan_rule"]

    @property
    def compliance_rules(self) -> dict[str, Any]:
        return self._data["compliance_rules"]

    @property
    def salary_regimes(self) -> dict[str, Any]:
        return self._data["salary_regimes"]

    @property
    def forms_mapping(self) -> dict[str, Any]:
        return self._data["forms_mapping"]

    def find_section(self, query: str) -> dict[str, Any]:
        """Find a TDS section by exact code, act_section, or legacy 1961 section."""
        norm = query.strip().lower()
        if not norm:
            raise KeyError("Section query cannot be empty.")

        for item in self.sections:
            if item["code"].lower() == norm:
                return item

        for item in self.sections:
            if item["act_section"].lower() == norm:
                return item

        for item in self.sections:
            legacy = str(item.get("legacy_section", "")).lower()
            legacy_parts = [p.strip() for p in legacy.split("/")]
            if legacy == norm or norm in legacy_parts:
                return item

        # Substring fallback for convenience (e.g., "194J" matching "194J(b)" or "393(1)-6(i)")
        matches = [
            item
            for item in self.sections
            if norm in item["code"].lower()
            or norm in str(item.get("legacy_section", "")).lower()
            or norm in item["category"].lower()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            codes = ", ".join(m["code"] for m in matches)
            raise KeyError(
                f"Ambiguous section '{query}'. Matching codes: {codes}. Please specify exact code."
            )
        raise KeyError(f"Unknown TDS section or code: '{query}'")


_DEFAULT_STORE: RuleStore | None = None


def get_default_store() -> RuleStore:
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = RuleStore()
    return _DEFAULT_STORE
