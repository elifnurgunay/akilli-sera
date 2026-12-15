"""MQTT topic sözleşmesi. contracts/README.md tablosu ile birebir aynı tutun."""
ROOT = "sera"

# --- Şablonlar -------------------------------------------------------------
TELEMETRY = ROOT + "/telemetry/{zone}/{type}/{sensor_id}"
COMMAND = ROOT + "/command/{zone}/{actuator_id}"
ACTUATOR_STATE = ROOT + "/actuator/{zone}/{actuator_id}/state"
TWIN_STATE = ROOT + "/twin/{zone}/state"
ALERT = ROOT + "/alert/{zone}"
MODE = ROOT + "/mode/{zone}/{actuator_id}"          # Otomatik/Manuel mod (API -> ikiz), retained
CONFIG_RULES = ROOT + "/config/rules"              # Kural seti (API -> kural motoru), retained
FAULT = ROOT + "/fault/{zone}/{actuator_id}"       # Arıza simülasyonu (geliştirici aracı -> ikiz)

# --- Abonelik wildcard'ları -------------------------------------------------
TELEMETRY_ALL = ROOT + "/telemetry/#"
COMMAND_ALL = ROOT + "/command/#"
ACTUATOR_STATE_ALL = ROOT + "/actuator/+/+/state"
TWIN_STATE_ALL = ROOT + "/twin/+/state"
ALERT_ALL = ROOT + "/alert/#"
MODE_ALL = ROOT + "/mode/#"
FAULT_ALL = ROOT + "/fault/#"


def telemetry(zone: str, type_: str, sensor_id: str) -> str:
    return TELEMETRY.format(zone=zone, type=type_, sensor_id=sensor_id)


def command(zone: str, actuator_id: str) -> str:
    return COMMAND.format(zone=zone, actuator_id=actuator_id)


def actuator_state(zone: str, actuator_id: str) -> str:
    return ACTUATOR_STATE.format(zone=zone, actuator_id=actuator_id)


def twin_state(zone: str) -> str:
    return TWIN_STATE.format(zone=zone)


def alert(zone: str) -> str:
    return ALERT.format(zone=zone)


def mode(zone: str, actuator_id: str) -> str:
    return MODE.format(zone=zone, actuator_id=actuator_id)


def fault(zone: str, actuator_id: str) -> str:
    return FAULT.format(zone=zone, actuator_id=actuator_id)


def zone_of_actuator(actuator_id: str) -> str:
    """'zone-A-fan-01' -> 'zone-A'"""
    return "-".join(actuator_id.split("-")[:2])


def actuator_id(zone: str, kind: str, index: int = 1) -> str:
    return f"{zone}-{kind}-{index:02d}"


def sensor_id(zone: str, type_: str, index: int) -> str:
    return f"{zone}-{type_}-{index:03d}"


def kind_of(topic: str) -> str:
    """'sera/telemetry/...' -> 'telemetry'. Hangi şemanın geçerli olduğunu bulmak için."""
    parts = topic.split("/")
    if len(parts) < 2 or parts[0] != ROOT:
        raise ValueError(f"Sözleşme dışı topic: {topic}")
    k = parts[1]
    if k == "actuator":
        return "actuator_state"
    if k == "twin":
        return "twin_state"
    if k == "mode":
        return "actuator_mode"
    if k == "fault":
        return "actuator_fault"
    if k == "config" and len(parts) > 2 and parts[2] == "rules":
        return "rule_set"
    return k
