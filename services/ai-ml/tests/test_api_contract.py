from __future__ import annotations

import sys
from pathlib import Path
from fastapi.routing import APIRoute

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from app.main import app
from app.schemas.models import GenerateRequest


def test_member_one_generation_contract_uses_generate_path():
    paths = {route.path for route in app.routes if isinstance(route, APIRoute)}
    assert "/generate" in paths
    assert "/optimize" not in paths


def test_generate_request_additive_prompt_fields_are_optional():
    request = GenerateRequest(
        opportunity_id="opp", original_code="pass", pattern="PY-MEM-001"
    )
    assert request.category is None
    assert request.target_start_line is None
    assert request.target_end_line is None
