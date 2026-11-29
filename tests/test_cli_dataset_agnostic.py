"""Architecture regression: the public CLI has one generic RUN entry point."""

from typer.testing import CliRunner

from fairmorph_engine.cli import app


def test_only_generic_run_entry_point_is_advertised():
    response = CliRunner().invoke(app, ["--help"])
    assert response.exit_code == 0
    for command in ("register-rules", "select-rules", "confirm-rules", "show-rules"):
        assert command in response.stdout
    assert "csphoc" not in response.stdout.lower()
    for removed in ("run-mapping", "stage-csv-mapping", "run-pipeline", "register-pipeline", "poc"):
        assert removed not in response.stdout


def test_removed_commands_cannot_execute():
    for command in ("csphoc", "run-mapping", "run-pipeline", "poc"):
        assert CliRunner().invoke(app, [command]).exit_code != 0
