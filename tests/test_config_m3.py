from __future__ import annotations

import pytest

from pr_sentinel.config import Config
from pr_sentinel.models import Severity


def test_min_severity_parses_labels():
    assert Config.model_validate({"min_severity": "warning"}).min_severity is Severity.WARN
    assert Config.model_validate({"min_severity": "critical"}).min_severity is Severity.CRITICAL
    assert Config.model_validate({"min_severity": 1}).min_severity is Severity.INFO


def test_min_severity_rejects_garbage():
    with pytest.raises(ValueError, match="unknown severity"):
        Config.model_validate({"min_severity": "nope"})


def test_per_path_threshold_override():
    config = Config.model_validate(
        {
            "thresholds": {"max_complexity": 10},
            "overrides": [{"paths": ["legacy/**"], "thresholds": {"max_complexity": 25}}],
        }
    )
    assert config.thresholds_for("app/x.py").max_complexity == 10
    assert config.thresholds_for("legacy/old.py").max_complexity == 25


def test_per_path_weight_override_last_match_wins():
    config = Config.model_validate(
        {
            "overrides": [
                {"paths": ["**/*.py"], "weights": {"secrets": 10}},
                {"paths": ["vault/**"], "weights": {"secrets": 99}},
            ]
        }
    )
    assert config.weights_for("app/x.py").secrets == 10
    assert config.weights_for("vault/x.py").secrets == 99
