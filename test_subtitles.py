import sys

import pytest

import subtitles
from subtitles import Line, Lines, build, parse, read_file, translate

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


def test_older_file_encodings_are_read_correctly_or_refused(tmp_path):
    path = tmp_path / "a.srt"
    text = "1\n00:00:01,000 --> 00:00:02,000\nCafé señor\n"
    for encoding in ("utf-8", "utf-8-sig", "utf-16"):
        path.write_bytes(text.encode(encoding))
        assert parse(read_file(path))[0].text == "Café señor"
    path.write_bytes(text.encode("cp1252"))
    with pytest.raises(ValueError, match="cp1252"):  # guessing could silently garble every line
        read_file(path)
    assert parse(read_file(path, "cp1252"))[0].text == "Café señor"
    with pytest.raises(ValueError, match="nonsense"):
        read_file(path, "nonsense")


def test_an_earlier_translation_is_not_overwritten(tmp_path, monkeypatch):
    movie, done = tmp_path / "movie.srt", tmp_path / "movie.urdu.srt"
    movie.write_text("1\n00:00:01,000 --> 00:00:02,000\nHello\n", encoding="utf-8")
    done.write_text("my corrections", encoding="utf-8")
    monkeypatch.setattr(subtitles, "ask_json", lambda *a: pytest.fail("the model should not be called"))
    monkeypatch.setattr(sys, "argv", ["subtitles.py", str(movie), "Urdu"])
    with pytest.raises(ValueError, match="already exists"):
        subtitles.main()
    assert done.read_text(encoding="utf-8") == "my corrections"


def test_reads_web_subtitles():
    vtt = "WEBVTT - my film\n\nNOTE made by hand\n\nintro\n00:01.000 --> 00:02.500 line:10%\n<i>Hello</i>\n\n01:00:03.000 --> 01:00:04.000\nBye\n"
    captions = parse(vtt)
    assert [(c.timing, c.text) for c in captions] == [
        ("00:00:01,000 --> 00:00:02,500", "<i>Hello</i>"), ("01:00:03,000 --> 01:00:04,000", "Bye")]
    assert parse(build(captions)) == captions


def test_a_translation_that_loses_a_tag_is_tried_again(monkeypatch):
    replies = iter(["<i>Salaam", "<i>Salaam</i>"])
    monkeypatch.setattr(subtitles, "ask_json", lambda *a: Lines(items=[Line(id=0, text=next(replies))]))
    result, failed = translate([subtitles.Caption("t", "<i>Hello</i>")], "Urdu")
    assert result[0].text == "<i>Salaam</i>" and failed == []


def test_all_captions_can_be_moved(tmp_path, monkeypatch, capsys):
    path = tmp_path / "film.srt"
    path.write_text(SRT, encoding="utf-8")
    times = lambda seconds: [c.timing for c in subtitles.shift(parse(SRT), seconds)]
    assert times(3599.5)[0] == "01:00:00,500 --> 01:00:02,000"
    assert times(-2)[:2] == ["00:00:00,000 --> 00:00:00,500", "00:00:01,000 --> 00:00:02,000"]
    monkeypatch.setattr(sys, "argv", ["subtitles.py", str(path), "--shift", "-2.5"])
    subtitles.main()
    assert "without 1 line(s)" in capsys.readouterr().out
    assert len(parse((tmp_path / "film.shifted.srt").read_text(encoding="utf-8"))) == 2
    monkeypatch.setattr(sys, "argv", ["subtitles.py", str(path), "--shift", "soon"])
    with pytest.raises(ValueError, match="number of seconds"):
        subtitles.main()


def test_lines_that_are_hard_to_read_are_listed():
    caption = subtitles.Caption
    assert subtitles.check(parse(SRT)) == []
    assert subtitles.check([
        caption("00:00:01,000 --> 00:00:02,000", "x" * 30), caption("00:00:01,500 --> 00:00:09,000", "<i>" + "x" * 43 + "</i>"),
        caption("00:00:10,000 --> 00:00:10,000", "Hi"), caption("01:00,000 --> 01:01,000", "<i>" + "x" * 20 + "</i>")]) == [
        "1: too fast to read (30 characters a second)", "2: starts before line 1 ends",
        "2: too long (at most 2 rows of 42 characters)", "3: ends before it starts"]


def test_plain_text_has_words_and_paragraphs_only():
    caption = lambda start, end, text: subtitles.Caption(f"00:00:{start:02},000 --> 00:00:{end:02},000", text)
    captions = [caption(1, 2, "<i>Hello</i>\nthere."), caption(3, 4, "Come in."), caption(9, 10, "Later."), caption(20, 21, "")]
    assert subtitles.plain_text(captions) == "Hello there. Come in.\n\nLater.\n"


def test_overlaps_are_repaired():
    srt = "1\n00:00:05,000 --> 00:00:09,000\nSecond\n\n2\n00:00:01,000 --> 00:00:06,500\nFirst\n"
    fixed = subtitles.fix(parse(srt))
    assert [(c.timing, c.text) for c in fixed] == [("00:00:01,000 --> 00:00:05,000", "First"), ("00:00:05,000 --> 00:00:09,000", "Second")]
    assert subtitles.check(fixed) == []


def test_drifting_subtitles_are_stretched(tmp_path, monkeypatch):
    captions = parse("1\n00:00:10,000 --> 01:00:00,000\nHi\n")
    assert subtitles.stretch(captions, 0.5)[0].timing == "00:00:05,000 --> 00:30:00,000"
    (tmp_path / "a.srt").write_text(build(captions))
    monkeypatch.setattr(sys, "argv", ["subtitles.py", str(tmp_path / "a.srt"), "--speed", "9"])
    with pytest.raises(ValueError, match="from 0.5 to 2"):
        subtitles.main()


def test_vtt_for_web_pages():
    captions = parse("1\n00:00:01,000 --> 00:00:02,500\n{\\an8}Hello\n\n2\n00:00:03,000 --> 00:00:04,000\nBye\n")
    text = subtitles.build_vtt(captions)
    assert text == "WEBVTT\n\n00:00:01.000 --> 00:00:02.500\nHello\n\n00:00:03.000 --> 00:00:04.000\nBye\n"
    assert [c.text for c in parse(text)] == ["Hello", "Bye"]


def test_two_languages_are_shown_together():
    one, two = parse(SRT), parse(SRT.replace("Bye", "خدا حافظ"))
    both = subtitles.together(one, two)
    assert both[2].text == "Bye\n<i>خدا حافظ</i>" and both[1].text == "12"
    with pytest.raises(ValueError, match="different timings"):
        subtitles.together(one, two[:2])


def test_an_empty_line_inside_a_subtitle_loses_nothing():
    text = "1\n00:00:01,000 --> 00:00:02,000\nHello\n\nWorld\n\n2\n00:00:03,000 --> 00:00:04,000\nBye"
    assert [c.text for c in parse(text)] == ["Hello\nWorld", "Bye"]
    assert [c.text for c in parse("WEBVTT\n\n00:01.000 --> 00:02.000\nHi\n\nNOTE for the editor")] == ["Hi"]


def test_short_times_are_written_in_full_for_the_web():
    assert "00:00:01.500 --> 01:00:02.000" in subtitles.build_vtt(parse("1\n0:00:01,5 --> 1:00:02,000\nHi"))


def test_two_parts_become_one():
    part = parse("1\n00:00:01,000 --> 00:00:02,000\nHi")
    assert [c.timing for c in subtitles.join(part, part, 60)] == ["00:00:01,000 --> 00:00:02,000", "00:01:01,000 --> 00:01:02,000"]
    with pytest.raises(ValueError, match="cannot start"):
        subtitles.join(part, part, 1)
