"""contracts/schemas altındaki JSON şemalarıyla mesaj doğrulama."""
import json
import os
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError as SchemaError  # noqa: F401  (dışa açılan isim)


def contracts_dir() -> Path:
    env = os.getenv("SERA_CONTRACTS_DIR")
    if env:
        return Path(env)
    # common/sera_common/schema.py -> repo kökü/contracts
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "contracts"
        if (cand / "schemas").is_dir():
            return cand
    raise FileNotFoundError("contracts/ bulunamadı; SERA_CONTRACTS_DIR ayarlayın")


@cache
def _validator(kind: str) -> Draft202012Validator:
    path = contracts_dir() / "schemas" / f"{kind}.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate(kind: str, msg: dict) -> dict:
    """Geçersizse SchemaError fırlatır, geçerliyse mesajı aynen döner.

    kind: telemetry | command | actuator_state | twin_state | alert | rule
    """
    _validator(kind).validate(msg)
    return msg


def is_valid(kind: str, msg: dict) -> bool:
    return _validator(kind).is_valid(msg)
