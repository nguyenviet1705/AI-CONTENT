from types import SimpleNamespace

from studio_core.asr_aligner import (
    extract_whisper_word_refined_segments,
    repair_cached_whisper_cues,
)


def _words(count, start=0.0):
    return [
        SimpleNamespace(
            word=f"词{i}" + ("。" if i % 6 == 5 else " "),
            start=start + i,
            end=start + i + 0.7,
        )
        for i in range(count)
    ]


def _text(words):
    return "".join(word.word for word in words).strip()


def _compact(text):
    return "".join(text.split())


def test_long_whisper_cue_uses_word_boundaries_without_losing_text():
    words = _words(63, start=0.2)
    raw = SimpleNamespace(start=0, end=63, text=_text(words), words=words)
    cues = extract_whisper_word_refined_segments([raw])

    assert len(cues) > 1
    assert _compact("".join(cue["text"] for cue in cues)) == _compact(raw.text)
    assert [cue["id"] for cue in cues] == list(range(1, len(cues) + 1))
    assert all(0.08 <= cue["end"] - cue["start"] <= 10.0 for cue in cues)
    assert all(cue["start"] in {round(word.start, 3) for word in words} for cue in cues)
    assert all(a["end"] <= b["start"] for a, b in zip(cues, cues[1:]))
    assert (cues[0]["start"], cues[-1]["end"]) == (0.2, 62.9)


def test_cached_repair_only_reads_long_region_and_preserves_neighbors():
    words = _words(27, start=0.35)
    before = {"id": 1, "start": 1, "end": 2, "text": "开头"}
    long = {"id": 2, "start": 20, "end": 46.7, "text": _text(words)}
    after = {"id": 3, "start": 47, "end": 48, "text": "结尾"}
    calls = []

    def recognize_window(start, end):
        calls.append((start, end))
        return [SimpleNamespace(words=[
            SimpleNamespace(word="之前", start=0.0, end=0.12),
            *words,
            SimpleNamespace(word="之后", start=27.15, end=27.30),
        ])]

    cues, repaired, unresolved = repair_cached_whisper_cues(
        [before, long, after], recognize_window
    )
    assert [(round(start, 2), round(end, 2)) for start, end in calls] == [(19.65, 47.05)]
    assert repaired == [2] and unresolved == []
    assert cues[0] == before
    assert cues[-1] == {**after, "id": len(cues)}
    assert _compact("".join(c["text"] for c in cues[1:-1])) == _compact(long["text"])
    assert all(long["start"] <= c["start"] < c["end"] <= long["end"] for c in cues[1:-1])


def test_cached_repair_keeps_source_when_rerecognition_changes_words():
    original = [{"id": 1, "start": 20.0, "end": 46.7, "text": "保留原来的内容"}]

    def recognize_window(start, end):
        return [SimpleNamespace(words=_words(27, start=0.35))]

    cues, repaired, unresolved = repair_cached_whisper_cues(original, recognize_window)
    assert cues == original
    assert not repaired and unresolved == [1]


def test_cached_repair_trims_long_silence_around_one_short_cue():
    words = _words(3, start=15.0)
    original = [{"id": 1, "start": 0.0, "end": 25.0, "text": _text(words)}]

    cues, repaired, unresolved = repair_cached_whisper_cues(
        original, lambda start, end: [SimpleNamespace(words=words)]
    )
    assert repaired == [1] and not unresolved
    assert cues == [{**original[0], "start": 15.0, "end": 17.7}]
