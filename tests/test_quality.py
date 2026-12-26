import json
import pytest
from eval import gate
from propose import render


def read(name):
    return json.loads((gate.ROOT / name).read_text(encoding="utf-8-sig"))


@pytest.mark.parametrize("change", [
    lambda code: "pass\n" + code,
    lambda code: code.replace(" is True", " is not True"),
    lambda code: code.replace(" is True", " is False"),
    lambda code: "invalid input",
    lambda code: None,
    lambda code: code * 50,
])
def test_untrusted_candidate(change):
    row = read("evidence/transfer.json")[0]
    row["pytest"] = change(row["pytest"])
    assert gate.measure(read("eval/transfer.json")[0], row) == (False, False)


@pytest.mark.parametrize("misses,exit_code", [(0, 0), (1, 0), (2, 1)])
def test_release_exit_code(tmp_path, monkeypatch, misses, exit_code):
    rows = read("evidence/transfer.json")
    cases = read("eval/transfer.json")
    assert [r["case"] for r in rows] == [c["id"] for c in cases]
    for row in rows[:misses]:
        row["pytest"] = render("decision", {"field": "sample_count", "value": 20, "accepted": True})
    replies = iter(rows)
    monkeypatch.setattr(gate, "generate", lambda *_: next(replies))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as result:
        gate.main()
    assert result.value.code == exit_code
    report = json.loads((tmp_path / "quality-gate.json").read_text())
    assert sum(r["correct"] for r in report) == 6
    assert sum(r["match"] for r in report) == 6 - misses
