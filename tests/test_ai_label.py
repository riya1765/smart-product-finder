import csv
import io
import json
import urllib.error

import pytest

from eval import ai_label


def fake_groq(monkeypatch, answers):
    """Each item is the text the model returns, or an exception to raise. Returns the requests it received."""
    seen = []

    def urlopen(request, timeout):
        seen.append(json.loads(request.data))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": answer}}]}).encode())

    monkeypatch.setattr(ai_label.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ai_label.time, "sleep", lambda _: None)
    return seen


@pytest.fixture
def folder(tmp_path, monkeypatch):
    with (tmp_path / "to_label.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["query_id", "query", "product_id", "name", "price", "category", "details", "label"])
        writer.writerows([["q1", "mouse", "a", "Mouse", 10, "x", "", ""], ["q1", "mouse", "b", "Mat", 5, "x", "", ""],
                          ["q2", "lamp", "c", "Lamp", 9, "x", "", ""]])
    monkeypatch.setattr(ai_label, "HERE", tmp_path)
    monkeypatch.setattr(ai_label, "OUTPUT", tmp_path / "ai_labels.csv")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    return tmp_path


def test_retries_bad_answers_and_saves_marks(folder, monkeypatch):
    too_fast = urllib.error.HTTPError("", 429, "", {"retry-after": "2"}, None)
    seen = fake_groq(monkeypatch, ['{"marks": {"0": 2}}', too_fast, '{"marks": {"0": 2, "1": 0}}', '{"marks": {"0": 1}}'])
    ai_label.main()
    assert ai_label.read_marks(folder / "ai_labels.csv") == {("q1", "a"): 2, ("q1", "b"): 0, ("q2", "c"): 1}
    assert len(seen) == 4


def test_continues_where_it_stopped(folder, monkeypatch):
    (folder / "ai_labels.csv").write_text("query_id,product_id,label\nq1,a,2\nq1,b,0\n")
    seen = fake_groq(monkeypatch, ['{"marks": {"0": 2}}'])
    ai_label.main()
    assert len(seen) == 1 and "lamp" in seen[0]["messages"][1]["content"]


def test_wrong_key_stops_with_a_clear_message(folder, monkeypatch):
    fake_groq(monkeypatch, [urllib.error.HTTPError("", 401, "", {}, None)])
    with pytest.raises(SystemExit, match="refused the key"):
        ai_label.main()


def test_agreement():
    person = {("q", "a"): 2, ("q", "b"): 1, ("q", "c"): 0, ("q", "d"): 0}
    assert "4 of 4 (100.0%)" in ai_label.agreement(person, person)
    text = ai_label.agreement({**person, ("q", "b"): 0}, person)
    assert "same mark 3 of 4 (75.0%)" in text and "'correct or not' 4 of 4" in text
