"""The Engine reports the version declared in pyproject.toml, nowhere else."""

import json
import tomllib
from pathlib import Path

from typer.testing import CliRunner

from fairmorph_engine import __version__
from fairmorph_engine.cli import app


def test_handshake_reports_the_declared_package_version():
    declared = tomllib.loads(
        (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]["version"]
    assert __version__ == declared
    result = json.loads(CliRunner().invoke(app, ["handshake"]).output)
    assert result["data"]["engine_version"] == declared
