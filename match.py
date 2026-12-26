"""Turn Kannada (script or romanised) text into a rough sound skeleton and rank catalogue songs by it."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from indic_transliteration import sanscript
from rapidfuzz import fuzz, process

KANNADA = re.compile(r"[\u0C80-\u0CFF]")


def romanise(text: str) -> str:
    """Readable lowercase Latin form, e.g. for a YouTube search box."""
    if KANNADA.search(text):
        text = sanscript.transliterate(text, sanscript.KANNADA, sanscript.ITRANS)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-zA-Z\s]", " ", text).lower()
    return re.sub(r"\s+", " ", text).strip()


def skeleton(text: str) -> str:
    """Spelling-tolerant key: 'Anisuthide Yaako Indu' and 'ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು' give the same string."""
    s = romanise(text)
    for a, b in (("oo", "u"), ("ee", "i"), ("aa", "a"), ("ii", "i"), ("uu", "u"),
                 ("w", "v"), ("z", "j"), ("sh", "s"), ("x", "ks")):
        s = s.replace(a, b)
    s = re.sub(r"([kgcjtdpb])h", r"\1", s)    # drop aspiration: th, dh, bh ...
    s = re.sub(r"m(?=[kgcjtdn])", "n", s)      # anusvara written as m before these
    s = re.sub(r"(.)\1+", r"\1", s)            # tt -> t, nn -> n
    return s


def _title_from_url(url: str) -> str:
    slug = urlparse(url).path.rstrip("/").split("/")[-1]
    slug = re.sub(r"\.\w+$", "", slug)
    return re.sub(r"[-_]+|\d+", " ", slug).strip()


def load_catalogue(path: str) -> list[dict]:
    """JSONL, one song per line. Uses title/song/name, else the URL's last part."""
    songs = []
    p = Path(path)
    if not p.exists():
        return songs
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, str):
            row = {"url": row}
        title = row.get("title") or row.get("song") or row.get("name") or row.get("song_title") \
            or _title_from_url(row.get("url", ""))
        if not title:
            continue
        row["title"] = title
        row["_key"] = skeleton(title)
        if row["_key"]:
            songs.append(row)
    return songs


def rank(query: str, songs: list[dict], limit: int = 8, cutoff: int = 70) -> list[dict]:
    key = skeleton(query)
    if not key or not songs:
        return []
    hits = process.extract(key, [s["_key"] for s in songs], scorer=fuzz.WRatio,
                           limit=limit, score_cutoff=cutoff)
    out = []
    for _, score, i in hits:
        song = {k: v for k, v in songs[i].items() if not k.startswith("_")}
        song["score"] = round(score)
        song["youtube"] = youtube_link(" ".join(str(x) for x in (song["title"], song.get("film") or song.get("movie") or "")))
        out.append(song)
    return out


def youtube_link(q: str) -> str:
    return "https://www.youtube.com/results?search_query=" + quote_plus(romanise(q) + " kannada song")


def search_links(text: str) -> list[dict]:
    roman = romanise(text)
    return [
        {"label": "YouTube (romanised words)", "url": youtube_link(text)},
        {"label": "Google: lyrics", "url": "https://www.google.com/search?q=" + quote_plus(f"{text} lyrics")},
        {"label": "Google: kannadafilmlyrics.com",
         "url": "https://www.google.com/search?q=" + quote_plus(f"site:kannadafilmlyrics.com {roman}")},
    ]
