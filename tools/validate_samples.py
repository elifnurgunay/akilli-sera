"""contracts/samples altındaki her örneği şemasına göre doğrular (CI'da çalışır)."""
import json
import sys

from sera_common import validate
from sera_common.schema import contracts_dir

errors = 0
samples = contracts_dir() / "samples"
for path in sorted(samples.iterdir()):
    # telemetry_stream_x.jsonl -> telemetry, command__manual.json -> command
    kind = path.stem.split("_stream")[0].split("__")[0]
    msgs = ([json.loads(line) for line in path.read_text().splitlines() if line.strip()]
            if path.suffix == ".jsonl" else [json.loads(path.read_text())])
    for m in msgs:
        try:
            validate(kind, m)
        except Exception as e:  # noqa: BLE001
            errors += 1
            print(f"✗ {path.name}: {e.message if hasattr(e, 'message') else e}")
    print(f"✓ {path.name} ({len(msgs)} mesaj, şema: {kind})")
sys.exit(1 if errors else 0)
