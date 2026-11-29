"""FAIRmorph Engine - Headless Core."""

from importlib.metadata import PackageNotFoundError, version

try:
    # The version is declared once, in pyproject.toml; installed and bundled
    # Engines read it from their package metadata.
    __version__ = version("fairmorph-engine")
except PackageNotFoundError:  # pragma: no cover - source tree without installation
    __version__ = "0+unknown"
