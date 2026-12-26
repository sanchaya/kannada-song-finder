import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from match import load_catalogue, rank, skeleton  # noqa: E402

SONGS = load_catalogue(str(Path(__file__).resolve().parents[1] / "data" / "sample_catalogue.jsonl"))


def top(q):
    hits = rank(q, SONGS)
    return hits[0]["title"] if hits else None


def test_script_and_roman_spellings_meet():
    assert skeleton("ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು") == skeleton("Anisuthide Yaako Indu")


def test_kannada_line_finds_song():
    assert top("ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು ನೀನೇನೆ ನನ್ನವಳೆಂದು") == "Anisuthide Yaako Indu"
    assert top("ಹುಟ್ಟಿದರೆ ಕನ್ನಡ ನಾಡಲ್ಲಿ ಹುಟ್ಟಬೇಕು") == "Huttidare Kannada Nadalli Huttabeku"


def test_rough_transcript_still_matches():
    # wrong vowel lengths and a dropped word, as singing transcripts often have
    assert top("ಹುಟಿದರೆ ಕನಡ ನಾಡಲಿ") == "Huttidare Kannada Nadalli Huttabeku"
    assert top("bombe helutaite") == "Bombe Helutaite"


def test_title_from_url_slug():
    assert top("ಈ ಸಂಜೆ ಯಾಕಾಗಿದೆ") == "ee sanje yakagide"


def test_unrelated_words_find_nothing():
    assert top("ನಾಳೆ ಬೆಳಿಗ್ಗೆ ಬ್ಯಾಂಕಿಗೆ ಹೋಗಬೇಕು") is None


def test_search_endpoint():
    r = TestClient(app).post("/api/search", json={"text": "jotheyali jothe"})
    d = r.json()
    assert r.status_code == 200 and d["catalogue"][0]["title"] == "Jotheyali Jothe Jotheyali"
    assert all(link["url"].startswith("https://") for link in d["links"])


def test_identify_without_keys_reads_audio(tmp_path):
    import subprocess
    wav = tmp_path / "tone.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=440:d=2", str(wav)], check=True)
    r = TestClient(app).post("/api/identify", files={"audio": ("tone.wav", wav.read_bytes(), "audio/wav")})
    assert r.status_code == 200 and r.json()["transcript"] == ""
    bad = TestClient(app).post("/api/identify", files={"audio": ("x.wav", b"not audio", "audio/wav")})
    assert bad.status_code == 400


def test_identify_uses_transcript(tmp_path, monkeypatch):
    import subprocess

    import app as appmod

    async def fake_transcribe(client, clip):
        assert clip[:4] == b"RIFF"  # server converted the clip to wav first
        return "ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು"
    monkeypatch.setattr(appmod, "transcribe", fake_transcribe)
    clip = tmp_path / "sung.webm"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=330:d=3", str(clip)], check=True)
    d = TestClient(app).post("/api/identify", files={"audio": ("sung.webm", clip.read_bytes(), "audio/webm")}).json()
    assert d["catalogue"][0]["title"] == "Anisuthide Yaako Indu"


def test_whole_clip_transcript_has_start_times(tmp_path, monkeypatch):
    import subprocess

    import app as appmod

    async def fake_transcribe(client, clip):
        return "ಸಾಲು"
    monkeypatch.setattr(appmod, "transcribe", fake_transcribe)
    monkeypatch.setattr(appmod, "LOCAL_OK", True)
    clip = tmp_path / "long.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=330:d=70", str(clip)], check=True)
    d = TestClient(app).post("/api/transcribe", files={"audio": ("long.wav", clip.read_bytes(), "audio/wav")}).json()
    assert [line["start"] for line in d["lines"]] == [0, 29, 58]
