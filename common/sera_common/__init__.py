"""Akıllı Sera ortak paketi. Tüm modüller sözleşmeye buradan erişir."""
from . import topics
from .crops import CROPS, CropProfile, ranges_of
from .samples import iter_jsonl, load_sample
from .schema import SchemaError, is_valid, validate
from .timeutil import now_iso

ZONES = ["zone-A", "zone-B", "zone-C", "zone-D"]
SENSOR_TYPES = ["humidity", "temperature", "co2", "ph"]
UNITS = {"humidity": "%", "temperature": "C", "co2": "ppm", "ph": "pH"}
ACTUATOR_KINDS = ["valve", "lamp", "fan", "doser"]

__all__ = [
    "topics", "validate", "is_valid", "SchemaError", "now_iso",
    "load_sample", "iter_jsonl", "ZONES", "SENSOR_TYPES", "UNITS",
    "ACTUATOR_KINDS", "CROPS", "CropProfile", "ranges_of",
]
