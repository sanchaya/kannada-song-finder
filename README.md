# ಹಾಡು ಹುಡುಕಿ · Kannada song finder

A [Sanchaya](https://sanchaya.org) tool, by [Sanchi Foundation](https://sanchifoundation.org). Try it in the browser: https://sanchaya.github.io/kannada-song-finder/

Sing or hum a line, play a song near the mic, upload a clip, or type the words you remember.
The app returns likely songs from your catalogue, YouTube renditions, and web searches for the lyrics.

## How it finds a song

1. **Words from the singing.** Audio is converted to 16 kHz mono (first 29 s) and transcribed in
   Kannada. By default this runs free on your own machine with
   [vasista22/whisper-kannada-small](https://huggingface.co/vasista22/whisper-kannada-small)
   (Apache-2.0). With a `SARVAM_API_KEY` it uses Sarvam's `saaras:v4` instead. In Chrome,
   "Live words" uses the browser's own Kannada speech recognition, which needs no key.
2. **Catalogue match.** Words are turned into a spelling-tolerant sound key, so `ಅನಿಸುತಿದೆ ಯಾಕೋ ಇಂದು`
   and `Anisuthide Yaako Indu` meet. Kannada film song titles are usually the first line, so a sung
   line finds the title even with wrong vowel lengths or a missing word.
3. **Recording match (optional).** With an AudD token, a clip of the released song playing nearby is
   fingerprinted. This does not work for your own singing.
4. **YouTube (optional)** results inline, and ready-made Google and YouTube search links always.

5. **The words themselves.** What was heard shows in an editable box with Copy and "Search these
   words", so you can fix a word and look the song up yourself. Tick "Write out the whole clip" on
   an upload to get a transcript of up to 10 minutes, one line per 29 seconds with its start time.

No lyrics text is stored or scraped; the app only links to where lyrics live.

## Run it on a Mac, free

```
brew install ffmpeg python@3.12          # once
cd kannada-song-finder
rm -rf .venv && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-local.txt
uvicorn app:app --port 8000
```

Open http://localhost:8000 in Chrome. The first recording or upload downloads the model
(about 1 GB, kept in `~/.cache/huggingface`), so it takes a minute; after that it works offline
and a 30-second clip takes a few seconds on Apple silicon. Typing words and "Live words" work
with or without the model. To use your song list:
`CATALOGUE_PATH=~/path/to/song_urls_dedup.jsonl uvicorn app:app --port 8000`.

For better accuracy at the cost of a ~3 GB download and slower runs:
`LOCAL_ASR_MODEL=vasista22/whisper-kannada-medium uvicorn app:app --port 8000`.

## The browser version on GitHub Pages

`.github/workflows/pages.yml` publishes `static/` to GitHub Pages on every push to `main`.
With no server behind it, the page works on its own:

- Speech to text runs on your device with [transformers.js](https://huggingface.co/docs/transformers.js).
  The workflow converts `vasista22/whisper-kannada-small` (Apache-2.0) to ONNX and serves it next to the page, about 250 MB that the browser downloads once.
  If that conversion fails, the page uses the general `onnx-community/whisper-small`, which is much weaker on Kannada.
- Live words (Chrome), typed words, and the YouTube and Google search links work as on the server.
- Matching against the song list, the recording fingerprint (AudD) and the YouTube API results need the server version, because they need the catalogue or API keys.

`.github/workflows/test.yml` runs the tests on every push.

## Settings (environment variables)

| Variable | What it turns on | Where to get it |
|---|---|---|
| `LOCAL_ASR_MODEL` | Free local model; empty turns it off | default `vasista22/whisper-kannada-small` |
| `SARVAM_API_KEY` | Paid transcription instead of the local model | indus.sarvam.ai; ₹100 free credit, then about ₹0.49 a minute |
| `AUDD_API_TOKEN` | Fingerprint match of a playing recording | dashboard.audd.io; 300 free requests |
| `YOUTUBE_API_KEY` | YouTube results on the page | Google Cloud, YouTube Data API v3 (free daily quota) |
| `CATALOGUE_PATH` | Your song list (JSONL) | default `data/sample_catalogue.jsonl` (6 sample songs) |

Catalogue lines can be `{"title": ..., "film": ..., "year": ..., "url": ...}`, or just a URL
(the title is read from the URL's last part), so `song_urls_dedup.jsonl` works as it is.

## Run

```
pip install -r requirements.txt   # needs ffmpeg on the machine; add requirements-local.txt for the free model
uvicorn app:app --reload
python -m pytest -q tests
```

Coolify: Dockerfile build pack, port 8000 (the image leaves out the local model; set `SARVAM_API_KEY`
or add `requirements-local.txt` to the Dockerfile), set the variables above, and mount your catalogue file
and point `CATALOGUE_PATH` at it.

## Licence

The code is under the GNU Affero General Public License v3.0 ([LICENSE](LICENSE)). The Kannada Whisper model that the Pages build serves is `vasista22/whisper-kannada-small`, under Apache-2.0.
