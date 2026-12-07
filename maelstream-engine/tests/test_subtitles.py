from maelstream_engine.core.transcript import Transcript, Word
from maelstream_engine.editing.subtitles import SubtitleStyle, build_ass, group_words


def words(*items: tuple[float, float, str]) -> list[Word]:
    return [Word(start, end, text) for start, end, text in items]


def test_groups_at_most_three_words() -> None:
    ws = words(*[(i * 0.3, i * 0.3 + 0.25, f"p{i}") for i in range(7)])
    assert [len(c) for c in group_words(ws)] == [3, 3, 1]


def test_long_pause_splits_group() -> None:
    ws = words((0.0, 0.3, "hola"), (0.35, 0.6, "chicos"), (3.0, 3.3, "vamos"))
    assert [[w.text for w in c] for c in group_words(ws)] == [["hola", "chicos"], ["vamos"]]


def test_sentence_end_splits_group() -> None:
    ws = words((0.0, 0.3, "hola."), (0.35, 0.6, "hoy"), (0.65, 0.9, "jugamos"))
    assert [[w.text for w in c] for c in group_words(ws)] == [["hola."], ["hoy", "jugamos"]]


def test_empty_transcript_has_no_dialogues() -> None:
    ass = build_ass(Transcript())
    assert "[Events]" in ass
    assert "Dialogue:" not in ass


def test_ass_structure_and_karaoke_timing() -> None:
    transcript = Transcript(words=words((1.0, 1.4, "hola"), (1.5, 2.0, "mundo")))
    ass = build_ass(transcript)

    assert "PlayResX: 1080" in ass and "PlayResY: 1920" in ass
    dialogues = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogues) == 1
    line = dialogues[0]
    # Empieza con la primera palabra y cada palabra se rellena hasta que empieza la siguiente
    assert "0:00:01.00" in line
    assert r"{\kf50}HOLA" in line  # 1.0 → 1.5 s = 50 centésimas
    assert r"{\kf50}MUNDO" in line  # 1.5 → 2.0 s


def test_text_is_escaped_and_uppercase_optional() -> None:
    transcript = Transcript(words=words((0.0, 0.5, "{hack}\\N")))
    ass = build_ass(transcript, SubtitleStyle(uppercase=False))
    dialogue = next(line for line in ass.splitlines() if line.startswith("Dialogue:"))
    assert "{hack}" not in dialogue
    assert "(hack)N" in dialogue


def test_subtitle_hold_does_not_overlap_next_chunk() -> None:
    transcript = Transcript(
        words=words((0.0, 0.3, "uno."), (0.4, 0.7, "dos."))  # dos bloques por el punto
    )
    lines = [x for x in build_ass(transcript).splitlines() if x.startswith("Dialogue:")]
    first_end = lines[0].split(",")[2]
    second_start = lines[1].split(",")[1]
    assert first_end <= second_start
