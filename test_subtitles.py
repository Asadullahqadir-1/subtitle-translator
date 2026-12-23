import pytest

import subtitles
from subtitles import Line, Lines, build, parse, translate

SRT = """\ufeff1\r
00:00:01,000 --> 00:00:02,500\r
Hello\r
there\r
\r
2
00:00:03,000 --> 00:00:04,000
12

3
00:00:05,000 --> 00:00:06,000
Bye
"""


def test_reads_and_writes_without_changing_anything():
    captions = parse(SRT)
    assert [c.text for c in captions] == ["Hello\nthere", "12", "Bye"]
    assert parse(build(captions)) == captions


def test_timings_stay_and_missed_lines_are_retried(monkeypatch):
    calls = []

    def fake(system, user, shape):
        calls.append(user)
        if len(calls) == 1:  # forgets 1 and 2, and invents 77
            return Lines(items=[Line(id=0, text="Salaam"), Line(id=77, text="?")])
        return Lines(items=[Line(id=1, text="Barah")] if user.startswith("1:") else [])
    monkeypatch.setattr(subtitles, "ask_json", fake)
    original = parse(SRT)
    result, failed = translate(original, "Urdu")
    assert [c.text for c in result] == ["Salaam", "Barah", "Bye"] and failed == [3]
    assert [c.timing for c in result] == [c.timing for c in original]


def test_wrong_file_is_refused():
    with pytest.raises(ValueError):
        parse("just some text")
