from datetime import UTC, datetime


def now_iso() -> str:
    """UTC, milisaniyeli ISO-8601: 2026-12-08T12:00:00.123Z"""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
