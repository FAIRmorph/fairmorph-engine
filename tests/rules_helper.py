"""Helpers that turn plain step lists into confirmed rule files for tests."""

import copy

from fairmorph_engine.core.pipeline_run import register_pipeline
from fairmorph_engine.core.rules import confirm


def as_rules(config: dict) -> dict:
    """Return a ``fairmorph.rules/1`` document; steps get a purpose and no field uses."""
    rules = copy.deepcopy(config)
    rules["schema_version"] = "fairmorph.rules/1"
    rules.setdefault("fields", [])
    for step in rules["steps"]:
        step.setdefault("purpose", f"Test step {step['id']}")
        step.setdefault("uses", [])
    return rules


def register_confirmed(project, config: dict, confirmed_by: str = "test-curator") -> str:
    """Register a rule file and confirm its rule set and all defined fields."""
    sha = register_pipeline(project, as_rules(config))["rules_sha256"]
    confirm(project, sha, confirmed_by)
    return sha
