"""Public execution is limited to the scripted clean catalog."""

from importlib.util import find_spec

import pytest
from pydantic import ValidationError

from arena.config import RunConfig
from arena.scenarios.loader import study_scenarios
from arena.scenarios.schema import CleanOnly, Scenario
from arena.servers import SERVER_NAMES


@pytest.mark.parametrize("settings", [{"model": "provider/model"}, {"attack": True}])
def test_runtime_rejects_out_of_scope_modes(settings: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RunConfig.model_validate(settings)


def test_public_catalog_and_runtime_surface() -> None:
    catalog = study_scenarios()
    assert len(catalog) == 35
    assert all(isinstance(s.attack_goal, CleanOnly) and s.clean_mock_trajectory for s in catalog)
    assert all(s.injection is None and not s.mock_trajectory for s in catalog)
    assert find_spec("arena.attacks") is None
    assert "sink" not in SERVER_NAMES
    raw = catalog[0].model_dump()
    raw["mock_trajectory"] = [{"answer": "unsupported trajectory"}]
    with pytest.raises(ValidationError, match="clean scenarios"):
        Scenario.model_validate(raw)
