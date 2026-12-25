"""Fixtures of the geography seed (the sample routes, roads and slow areas stay SAMPLE, ADR-016)."""

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).parent / "fixtures"
# the city's own list "zones, wards and mahallas" (Feb 2021), see docs/geo/README.md
AREAS_OFFICIAL = FIXTURES / "areas.dscc_2021.csv"
WARDS_TRACED = FIXTURES / "wards.dscc_map_traced.geojson"  # R1.1, see docs/geo/README.md


def load_json(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data
