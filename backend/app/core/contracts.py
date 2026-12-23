from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

_CONTRACTS_DIR = Path(__file__).resolve().parents[3] / "contracts" / "schemas"
_validators: dict[str, Draft202012Validator] = {}


def get_validator(schema_name: str) -> Draft202012Validator:
    if schema_name not in _validators:
        path = _CONTRACTS_DIR / f"{schema_name}.schema.json"
        schema = json.loads(path.read_text(encoding="utf-8"))
        _validators[schema_name] = Draft202012Validator(schema)
    return _validators[schema_name]


def validate_contract(schema_name: str, payload: dict[str, Any]) -> None:
    validator = get_validator(schema_name)
    validator.validate(payload)
