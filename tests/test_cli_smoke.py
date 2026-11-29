"""Smoke test for the CLI protocol used by the Workbench."""

import json
import subprocess
import sys


def test_handshake_emits_one_ndjson_result():
    completed = subprocess.run(
        [sys.executable, "-m", "fairmorph_engine.cli", "handshake"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    events = [json.loads(line) for line in completed.stdout.splitlines()]
    assert len(events) == 1
    result = events[0]
    assert result["event"] == "result" and result["status"] == "success"
    assert result["data"]["protocol_version"] == "fairmorph.ndjson/1"
    assert result["data"]["run_schema_version"] == "fairmorph.run/1"
    assert "poc" not in result["data"]["commands"]
