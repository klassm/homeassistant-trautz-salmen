from pathlib import Path

import pytest

FIXTURE_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def fixtures():
    """Load the real page snapshots from the live probing session."""

    def load(name: str) -> str:
        return (FIXTURE_DIR / name).read_text(encoding="utf-8")

    return load
