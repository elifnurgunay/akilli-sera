"""Sözleşme mesajı -> (tablo, satır) dönüşümü. Saf fonksiyon, DB gerektirmez."""
import json

from sera_common.topics import kind_of


def to_row(topic: str, m: dict) -> tuple[str, dict] | None:
    kind = kind_of(topic)
    if kind == "telemetry":
        return "telemetry", {"ts": m["ts"], "sensor_id": m["sensorId"], "zone": m["zone"],
                             "type": m["type"], "value": m["value"], "unit": m["unit"],
                             "quality": m.get("quality", "ok")}
    if kind == "command":
        return "commands", {"ts": m["ts"], "command_id": m["commandId"], "actuator_id": m["actuatorId"],
                            "zone": m["zone"], "action": m["action"], "level": m.get("level"),
                            "duration_sec": m.get("durationSec"),
                            "rule_id": m["source"].get("ruleId"), "issued_by": m["source"].get("user"),
                            "reason": m["source"].get("reason")}
    if kind == "actuator_state":
        return "actuator_states", {"ts": m["ts"], "actuator_id": m["actuatorId"], "zone": m["zone"],
                                   "state": m["state"], "level": m["level"], "mode": m.get("mode")}
    if kind == "alert":
        return "alerts", {"ts": m["ts"], "alert_id": m["alertId"], "zone": m["zone"],
                          "rule_id": m["ruleId"], "severity": m["severity"], "message": m["message"],
                          "snapshot": json.dumps(m.get("snapshot", {}))}
    return None  # twin_state şimdilik saklanmıyor (TODO: istenirse ekle)


def insert_sql(table: str, row: dict) -> str:
    """Idempotent INSERT: aynı satır ikinci kez gelirse (MQTT tekrar teslimi, disk tamponundan
    yeniden aktarım) benzersiz indeks sayesinde sessizce yok sayılır. İndeksler: init.sql."""
    cols = ", ".join(row)
    vals = ", ".join(f"%({c})s" for c in row)
    return f"INSERT INTO {table} ({cols}) VALUES ({vals}) ON CONFLICT DO NOTHING"
