"""Rules of this repo that a reviewer would otherwise have to remember."""
import dataclasses
from pathlib import Path

from ddrreport.settings import Settings

ROOT = Path(__file__).parent.parent


def test_files_stay_short():
    long = {str(p.relative_to(ROOT)): n for p in ROOT.rglob("*.py") if (n := len(p.read_text().splitlines())) > 350}
    assert not long


def test_every_setting_is_documented():
    text = (ROOT / "docs/settings.md").read_text()
    assert not [f.name for f in dataclasses.fields(Settings) if f"`{f.name}`" not in text]
