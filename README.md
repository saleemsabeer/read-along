# read-along

Study notes that read themselves to you. Press play and the line being read lights up. Tap any line and the audio jumps there.

**Live demo:** https://read-along-henna.vercel.app

![A read-along page playing: the spoken sentence and its line in the notes are lit](docs/demo.gif)

You write the notes in a small Markdown-like file, bring one audio clip per card (your own voice or any text-to-speech), and `readalong.py` times every sentence against the audio and builds a single static page.

## Why

I wanted to read my notes and listen to them at the same time while studying for an exam. Most tools give you the audio or the text, not the two locked together, so I built the page I wanted.

## Quick start

You need Python 3.9 or newer and [ffmpeg](https://ffmpeg.org/).

```bash
pip install -r requirements.txt

# 1. See what each card will say, and the file names the audio needs
python readalong.py script examples/cloud-security/notes.md

# 2. Put one audio file per card in examples/cloud-security/audio/ (the sample ships with them)

# 3. Build the page
python readalong.py build examples/cloud-security/notes.md --out site
python -m http.server --directory site 8000   # then open http://localhost:8000
```

The built sample is in [`docs/`](docs/). It's the same page that runs at https://read-along-henna.vercel.app, and GitHub Pages can host it too.

## The notes file

```markdown
# Cloud security basics
> A short read-along. Press play and follow the lit line.

## [IAM] Identity and access

### Who are you, and what may you do?
say: Identity and access. Who are you, and what may you do?
- **Authentication** proves who you are ((passwords, keys, MFA))
  say: Authentication proves who you are. Passwords, keys and multi-factor prompts all do that job.
- ==Least privilege== → grant only what the task needs
! One shared admin account for the whole team
```

| You write | You get |
| --- | --- |
| `# Title` and `> subtitle` | The page heading |
| `## [Chip] Section` | A section, with a short label for the jump buttons |
| `### Card` | One block of notes. One audio clip belongs to each card |
| `- line` | A line of the card |
| `! line` | A trap line, shown in red |
| `say: ...` under a card title or a line | What is read aloud for it. Without it, the line is read as written |
| `**bold**`, `==highlight==`, `` `code` ``, `((note))` | Emphasis inside a line |

Write numbers and acronyms in `say:` the way they should be spoken ("four twenty-nine", "T L S"). The voice reads them better, and the timing is more exact.

## Audio

Each card needs one file named after it: `01-01-who-are-you-and-what-may-you-do.mp3` for the first card of the first section. `python readalong.py script notes.md` prints the names and writes the text to read into a `narration/` folder. MP3 and WAV are tested. M4A, OGG and FLAC are read through ffmpeg in the same way.

- **Your own voice:** read each narration file into a recorder and save it under the matching name.
- **Any text-to-speech tool:** paste the narration text in and save the result under the matching name.
- **Free and offline:** `python readalong.py tts notes.md` uses the open [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) model. Install `kokoro-onnx` and `soundfile`, download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from that project's releases, and pass their paths with `--model` and `--voices`.

## How the timing works

1. The narration is split into sentences, and each sentence remembers which line it reads.
2. [PocketSphinx](https://github.com/cmusphinx/pocketsphinx) force-aligns the words to the audio, which gives every sentence a start time. Words it does not know get a rough spelling-to-sound guess, which is enough to place them.
3. Every sentence break is checked against a measured pause in the audio. The build prints the score, for example `8 of 8 sentence breaks on a pause`.
4. If alignment is not possible, the build falls back to sharing the time out by sentence length and snapping each break to the nearest pause. It says `estimated` when it does.

The audio must say what the narration says. If you ad-lib while recording, fix the `say:` text to match and build again.

## What the page does

- One player for the whole page, with a button per section and a play button per card
- The spoken sentence and its line in the notes light up together
- Tap a sentence or a line to jump the audio there
- Space plays and pauses, the arrow keys move one sentence
- Speed control, and "Play all" to run from card to card
- Works on a phone: the notes stack above the words, and the current line shows in the player

The page is one HTML file plus the audio. It needs no server code and no account, so any static host works.

## Limits

- English only for now, because the aligner's pronunciation dictionary is English.
- A card's audio is one file. Very long cards are easier to follow when split.
- The page loads its fonts from Google Fonts and falls back to system fonts offline.

## Credits and licence

Built by Saleem Sabeer. MIT licence, see [LICENSE](LICENSE).

The sample narration was made with the Kokoro-82M voice model (Apache 2.0), voice `af_heart`. The sample notes are original and are free to reuse under the same MIT licence.
