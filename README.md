# ಹಾಡು ಹುಡುಕಿ · Kannada song finder

Sing or hum a line, play a song near the mic, upload a clip, or type the words you remember.
The app returns likely songs from your catalogue, YouTube renditions, and web searches for the lyrics.

## How it finds a song

1. **Words from the singing.** Audio is converted to 16 kHz mono (first 29 s) and transcribed with
   Sarvam's `saaras:v4` model in Kannada. In Chrome, "Live words" uses the browser's own Kannada
   speech recognition instead, which needs no key.
2. **Catalogue match.** Words are turned into a spelling-tolerant sound key, so `ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು`
   and `Anisuthide Yaako Indu` meet. Kannada film song titles are usually the first line, so a sung
   line finds the title even with wrong vowel lengths or a missing word.
3. **Recording match (optional).** With an AudD token, a clip of the released song playing nearby is
   fingerprinted. This does not work for your own singing.
4. **YouTube (optional)** results inline, and ready-made Google and YouTube search links always.

No lyrics text is stored or scraped; the app only links to where lyrics live.

## Settings (environment variables)

| Variable | What it turns on | Where to get it |
|---|---|---|
| `SARVAM_API_KEY` | Transcribing recordings and uploads | indus.sarvam.ai; ₹100 free credit, then about ₹0.49 a minute |
| `AUDD_API_TOKEN` | Fingerprint match of a playing recording | dashboard.audd.io; 300 free requests |
| `YOUTUBE_API_KEY` | YouTube results on the page | Google Cloud, YouTube Data API v3 (free daily quota) |
| `CATALOGUE_PATH` | Your song list (JSONL) | default `data/sample_catalogue.jsonl` (6 sample songs) |

Catalogue lines can be `{"title": ..., "film": ..., "year": ..., "url": ...}`, or just a URL
(the title is read from the URL's last part), so `song_urls_dedup.jsonl` works as it is.

## Run

```
pip install -r requirements.txt   # needs ffmpeg on the machine
uvicorn app:app --reload
python -m pytest -q tests
```

Coolify: Dockerfile build pack, port 8000, set the variables above, and mount your catalogue file
and point `CATALOGUE_PATH` at it.
