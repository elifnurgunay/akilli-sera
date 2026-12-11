"""Akıllı Sera ortak paketi. Tüm modüller sözleşmeye buradan erişir."""
from . import topics
from .samples import iter_jsonl, load_sample
from .schema import SchemaError, is_valid, validate
from .timeutil import now_iso

ZONES = ["zone-A", "zone-B", "zone-C", "zone-D"]
SENSOR_TYPES = ["humidity", "temperature", "co2", "ph"]
UNITS = {"humidity": "%", "temperature": "C", "co2": "ppm", "ph": "pH"}
NORMAL_RANGES = {
    "humidity": (50.0, 80.0),
    "temperature": (18.0, 28.0),
    "co2": (400.0, 1200.0),
    "ph": (5.5, 6.5),
}
ACTUATOR_KINDS = ["valve", "lamp", "fan", "doser"]

__all__ = [
    "topics", "validate", "is_valid", "SchemaError", "now_iso",
    "load_sample", "iter_jsonl", "ZONES", "SENSOR_TYPES", "UNITS",
    "NORMAL_RANGES", "ACTUATOR_KINDS",
]
