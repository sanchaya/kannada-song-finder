"""Kannada song finder: sing, hum a line, upload a clip or type words; get likely songs and where to find their lyrics."""
import asyncio
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from match import load_catalogue, rank, romanise, search_links

HERE = Path(__file__).parent
SARVAM_KEY = os.getenv("SARVAM_API_KEY", "")
AUDD_TOKEN = os.getenv("AUDD_API_TOKEN", "")
YOUTUBE_KEY = os.getenv("YOUTUBE_API_KEY", "")
LOCAL_MODEL = os.getenv("LOCAL_ASR_MODEL", "vasista22/whisper-kannada-small")  # set empty to turn off
LOCAL_OK = bool(LOCAL_MODEL) and importlib.util.find_spec("transformers") is not None
MAX_UPLOAD = 25 * 1024 * 1024
_asr = None

SONGS = load_catalogue(os.getenv("CATALOGUE_PATH", str(HERE / "data" / "sample_catalogue.jsonl")))
app = FastAPI(title="Kannada song finder")
app.mount("/img", StaticFiles(directory=HERE / "static" / "img"), name="img")


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/status")
def status():
    return {"catalogue_songs": len(SONGS), "transcribe": "sarvam" if SARVAM_KEY else ("local" if LOCAL_OK else ""),
            "fingerprint": bool(AUDD_TOKEN), "youtube": bool(YOUTUBE_KEY)}


class Words(BaseModel):
    text: str


@app.post("/api/search")
async def search_words(body: Words):
    return await results(body.text.strip()[:500], fingerprint=None)


CHUNK = 29  # Sarvam's REST limit is 30 s; Whisper also works on 30 s windows


async def read_chunks(audio: UploadFile, seconds: int) -> list[bytes]:
    """First `seconds` of the upload as 16 kHz mono wav pieces of CHUNK seconds."""
    raw = await audio.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(413, "Clip is too big; 25 MB at most.")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "in"
        src.write_bytes(raw)
        done = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-t", str(seconds),
                               "-ac", "1", "-ar", "16000", "-f", "segment", "-segment_time", str(CHUNK),
                               str(Path(tmp) / "c%03d.wav")], capture_output=True)
        chunks = [c.read_bytes() for c in sorted(Path(tmp).glob("c*.wav"))]
    if done.returncode or not chunks:
        raise HTTPException(400, "Couldn't read that audio file.")
    return chunks


@app.post("/api/identify")
async def identify(audio: UploadFile = File(...), text: str = Form("")):
    clip = (await read_chunks(audio, CHUNK))[0]
    async with httpx.AsyncClient(timeout=60) as client:
        fingerprint = await audd(client, clip)
        transcript = text.strip() or await transcribe(client, clip)
    return await results(transcript, fingerprint)


@app.post("/api/transcribe")
async def transcribe_whole(audio: UploadFile = File(...)):
    """Write out a whole clip (up to 10 minutes) in 29-second pieces, each with its start time."""
    if not (SARVAM_KEY or LOCAL_OK):
        raise HTTPException(400, "Transcription isn't set up; install requirements-local.txt or add a Sarvam key.")
    chunks = await read_chunks(audio, 600)
    async with httpx.AsyncClient(timeout=60) as client:
        return {"lines": [{"start": i * CHUNK, "text": await transcribe(client, c)} for i, c in enumerate(chunks)]}


def local_transcribe(clip: bytes) -> str:
    """Free, offline: a Kannada fine-tune of Whisper, downloaded once (~1 GB) on first use."""
    global _asr
    if _asr is None:
        from transformers import pipeline
        _asr = pipeline("automatic-speech-recognition", model=LOCAL_MODEL, device="cpu")
    try:
        return _asr(clip, generate_kwargs={"language": "kn", "task": "transcribe"})["text"].strip()
    except ValueError:  # some fine-tunes ship an older generation config without language ids
        return _asr(clip)["text"].strip()


async def transcribe(client: httpx.AsyncClient, clip: bytes) -> str:
    if not SARVAM_KEY:
        return await asyncio.to_thread(local_transcribe, clip) if LOCAL_OK else ""
    r = await client.post("https://api.sarvam.ai/speech-to-text",
                          headers={"api-subscription-key": SARVAM_KEY},
                          files={"file": ("clip.wav", clip, "audio/wav")},
                          data={"model": "saaras:v4", "mode": "transcribe", "language_code": "kn-IN"})
    if r.status_code != 200:
        raise HTTPException(502, f"Transcription failed ({r.status_code}).")
    return r.json().get("transcript", "")


async def audd(client: httpx.AsyncClient, clip: bytes):
    """Fingerprint match: works when the clip is the released recording playing, not for one's own singing."""
    if not AUDD_TOKEN:
        return None
    r = await client.post("https://api.audd.io/", data={"api_token": AUDD_TOKEN},
                          files={"file": ("clip.wav", clip, "audio/wav")})
    res = r.json().get("result") if r.status_code == 200 else None
    return {k: res.get(k) for k in ("artist", "title", "album", "release_date", "song_link")} if res else None


async def youtube(text: str) -> list[dict]:
    if not (YOUTUBE_KEY and text):
        return []
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get("https://www.googleapis.com/youtube/v3/search",
                             params={"part": "snippet", "type": "video", "maxResults": 6,
                                     "q": romanise(text) + " kannada song", "key": YOUTUBE_KEY})
    if r.status_code != 200:
        return []
    return [{"title": i["snippet"]["title"], "channel": i["snippet"]["channelTitle"],
             "url": "https://www.youtube.com/watch?v=" + i["id"]["videoId"]}
            for i in r.json().get("items", [])]


async def results(transcript: str, fingerprint):
    return {"transcript": transcript, "romanised": romanise(transcript),
            "fingerprint": fingerprint, "catalogue": rank(transcript, SONGS),
            "youtube": await youtube(transcript),
            "links": search_links(transcript) if transcript else []}
