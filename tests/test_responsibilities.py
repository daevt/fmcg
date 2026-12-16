"""Keep the working agreement synchronized with the local project."""

from collections import Counter
from xml.etree import ElementTree
from zipfile import ZipFile

import yaml

from fmcg.paths import ROOT


def test_assignment_coverage():
    mapping = yaml.safe_load((ROOT / "config/roles.yaml").read_text(encoding="utf-8"))
    assert len(mapping) == 5
    assert len({m["branch"] for m in mapping.values()}) == 5
    for code, m in mapping.items():
        assert m["branch"].startswith("role/") and not m["branch"].startswith("role/role-")
        assert m["review"] in mapping and m["review"] != code
        assert all((ROOT / "tests" / f"test_{t}.py").is_file() for t in m["tests"])
    for key, expected in [("notebooks", range(24)), ("slides", range(1, 16))]:
        assert Counter(i for m in mapping.values() for i in m[key]) == Counter(expected)
    assert Counter(int(b[:2]) for m in mapping.values() for b in m["lead"]) == Counter(range(1, 14))
    actual = {int(p.name[:2]) for p in (ROOT / "notebooks").glob("*.ipynb")}
    assert actual == set(range(24))

    checks = {f"test_{name}.py" for m in mapping.values() for name in m["tests"]}
    assert checks == {p.name for p in (ROOT / "tests").glob("test_*.py")} - {"test_responsibilities.py"}


def test_presentation_handover():
    mapping = yaml.safe_load((ROOT / "config/roles.yaml").read_text(encoding="utf-8"))
    with ZipFile(ROOT / "reports" / "FMCG.pptx") as deck:
        assert (
            sum(p.startswith("ppt/slides/slide") and p.endswith(".xml") for p in deck.namelist()) == 15
        )
        for code, member in mapping.items():
            for n in member["slides"]:
                note = ElementTree.fromstring(deck.read(f"ppt/notesSlides/notesSlide{n}.xml"))
                assert f"Proposed presenter {code} ({member['role']})" in "".join(note.itertext())
