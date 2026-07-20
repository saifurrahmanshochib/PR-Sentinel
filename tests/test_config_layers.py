from __future__ import annotations

from pr_sentinel.config import Config


def test_layers_later_wins_for_scalars():
    config = Config.from_layers(
        [
            {"thresholds": {"max_complexity": 10, "max_pr_lines": 400}},
            {"thresholds": {"max_complexity": 25}},  # org/repo overlay
        ]
    )
    # Overlaid key replaced; sibling key preserved via deep merge.
    assert config.thresholds.max_complexity == 25
    assert config.thresholds.max_pr_lines == 400


def test_layers_deep_merge_across_sections():
    config = Config.from_layers(
        [
            {"weights": {"secrets": 50}, "checks": {"churn": True}},
            {"checks": {"churn": False}},
        ]
    )
    assert config.weights.secrets == 50
    assert config.checks.churn is False


def test_layers_lists_are_replaced_not_appended():
    config = Config.from_layers(
        [
            {"custom_secret_patterns": ["A"]},
            {"custom_secret_patterns": ["B", "C"]},
        ]
    )
    assert config.custom_secret_patterns == ["B", "C"]


def test_none_layers_ignored():
    config = Config.from_layers([None, {"min_severity": "warning"}, None])
    assert config.min_severity.label == "warning"


def test_empty_layers_give_defaults():
    assert Config.from_layers([None, None]).thresholds.max_complexity == 10
