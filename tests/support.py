"""Shared test settings: which SEC input bundle the integration tests run on.

The full original SEC JSON bundle (sources/sec) is not stored in the repository.
When it is absent, integration tests use tests/fixtures/sec_reduced, a reduced
copy that keeps every published observation at its original JSON position.
"""

from pathlib import Path

from finsight.facts import COMPANIES

ROOT = Path(__file__).resolve().parents[1]
FULL_SOURCE = ROOT / "sources/sec"
FIXTURE_SOURCE = ROOT / "tests/fixtures/sec_reduced"
RELEASE = ROOT / "outputs/latest"


def _complete(folder: Path) -> bool:
    return (folder / "sha256.json").is_file() and all(
        (folder / kind / f"CIK{company['cik']}.json").is_file()
        for kind in ("companyfacts", "submissions")
        for company in COMPANIES.values()
    )


HAS_FULL_SOURCES = _complete(FULL_SOURCE)
SOURCE = FULL_SOURCE if HAS_FULL_SOURCES else FIXTURE_SOURCE


def normalized_text(path: Path) -> str:
    """CSV text with line endings normalised (git may store CRLF output as LF)."""
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")
