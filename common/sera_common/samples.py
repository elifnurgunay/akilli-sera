"""contracts/samples altındaki örnek mesajlara erişim (mock / test için)."""
import json
from collections.abc import Iterator

from .schema import contracts_dir


def load_sample(name: str) -> dict:
    """load_sample('telemetry') -> contracts/samples/telemetry.json içeriği"""
    return json.loads((contracts_dir() / "samples" / f"{name}.json").read_text(encoding="utf-8"))


def iter_jsonl(name: str) -> Iterator[dict]:
    """iter_jsonl('telemetry_stream_drought') -> her satır bir mesaj"""
    with open(contracts_dir() / "samples" / f"{name}.jsonl", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
