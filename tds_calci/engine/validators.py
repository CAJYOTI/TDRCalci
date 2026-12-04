"""Indian tax identifier validators (PAN, TAN, GSTIN)."""

from __future__ import annotations

import re
from dataclasses import dataclass

PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
TAN_PATTERN = re.compile(r"^[A-Z]{4}[0-9]{5}[A-Z]$")
GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

PAN_ENTITY_TYPES = {
    "P": "Individual",
    "C": "Company",
    "H": "Hindu Undivided Family (HUF)",
    "F": "Firm / LLP",
    "A": "Association of Persons (AOP)",
    "T": "Trust (AOP)",
    "B": "Body of Individuals (BOI)",
    "L": "Local Authority",
    "J": "Artificial Juridical Person",
    "G": "Government",
}

GSTIN_STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan",
    "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh",
    "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura",
    "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand",
    "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra", "29": "Karnataka",
    "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman & Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh",
}


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    identifier: str
    kind: str
    entity_type: str | None = None
    state_name: str | None = None
    embedded_pan: str | None = None
    reason: str = ""


def validate_pan(pan: str) -> ValidationResult:
    """Validate a 10-character Indian PAN and decode its 4th-character entity type."""
    cleaned = (pan or "").strip().upper()
    if not PAN_PATTERN.match(cleaned):
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="PAN",
            reason="PAN must match format AAAAA9999A (5 letters, 4 digits, 1 letter).",
        )
    entity_char = cleaned[3]
    entity_type = PAN_ENTITY_TYPES.get(entity_char)
    if entity_type is None:
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="PAN",
            reason=f"Invalid 4th character '{entity_char}' in PAN.",
        )
    return ValidationResult(
        valid=True,
        identifier=cleaned,
        kind="PAN",
        entity_type=entity_type,
        reason="Valid PAN format.",
    )


def validate_tan(tan: str) -> ValidationResult:
    """Validate a 10-character Indian TAN (Tax Deduction and Collection Account Number)."""
    cleaned = (tan or "").strip().upper()
    if not TAN_PATTERN.match(cleaned):
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="TAN",
            reason="TAN must match format AAAA99999A (4 letters, 5 digits, 1 letter).",
        )
    return ValidationResult(valid=True, identifier=cleaned, kind="TAN", reason="Valid TAN format.")


def _gstin_checksum_valid(gstin: str) -> bool:
    """Verify the 15th check digit of a GSTIN using mod-36 Luhn-like algorithm."""
    charset = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    factor = 1
    total = 0
    for ch in gstin[:14]:
        code_point = charset.index(ch)
        digit = factor * code_point
        factor = 2 if factor == 1 else 1
        digit = (digit // 36) + (digit % 36)
        total += digit
    check_code = (36 - (total % 36)) % 36
    return gstin[14] == charset[check_code]


def validate_gstin(gstin: str) -> ValidationResult:
    """Validate a 15-character GSTIN including embedded PAN and check digit."""
    cleaned = (gstin or "").strip().upper()
    if not GSTIN_PATTERN.match(cleaned):
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="GSTIN",
            reason="GSTIN must match 15-character format (2-digit state + 10-char PAN + entity + Z + check).",
        )
    pan_res = validate_pan(cleaned[2:12])
    if not pan_res.valid:
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="GSTIN",
            reason=f"Embedded PAN invalid: {pan_res.reason}",
        )
    if not _gstin_checksum_valid(cleaned):
        return ValidationResult(
            valid=False,
            identifier=cleaned,
            kind="GSTIN",
            reason="GSTIN checksum (15th character) failed.",
        )
    return ValidationResult(
        valid=True,
        identifier=cleaned,
        kind="GSTIN",
        entity_type=pan_res.entity_type,
        state_name=GSTIN_STATE_CODES.get(cleaned[:2]),
        embedded_pan=cleaned[2:12],
        reason="Valid GSTIN format and checksum.",
    )
