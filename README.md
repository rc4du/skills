# skills

Claude Code skills for a read → quiz → gaps → Anki learning flow. A card is made only for what you actually forgot or chose to keep.

A fourth skill sits outside that flow: `/anki-english-vocab` turns English words met while reading into Anki cards with an image and audio.

## Flow

1. Read or watch the source.
2. `/ingest-source <url | file>` writes `~/study/<slug>/content.md` and `meta.json`, or skip it: `/quiz-me <url | file>` ingests first.
3. `/quiz-me <slug>` generates the questions and opens the quiz in your browser; long sources ask which sections to cover.
4. Answer, mark `I GUESSED` when you did, use `SHOW HINT` on free questions, skip what you like.
5. On the results page tick what to keep as a card and press `SUBMIT`.
6. `quiz-me` grades the free answers, prints the score and the gap list, and offers `/anki-cards`.
7. `/anki-cards <slug>` drafts cards for the gaps and opens the approval page.
8. Approve, and the cards land in Anki through AnkiConnect, tagged `learn-flow`.

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) — every script runs with `uv run`, nothing is installed globally.
- [`defuddle`](https://github.com/kepano/defuddle) CLI (`npm install -g defuddle`) — web pages, used by `ingest-source`.
- Anki with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on, code `2055492159` — used by `anki-cards` and `anki-english-vocab`.
  Install it with Tools > Add-ons > Get Add-ons..., paste the code, restart Anki and leave it open on your profile. Checked on 2026-09-16: the first request from `anki.py` is granted without a dialog and without an API key. If you set `apiKey` in the add-on config, export `ANKICONNECT_API_KEY` in the shell that runs Claude Code. `sync` after adding cards needs an AnkiWeb login inside Anki; without it the skill reports `sync failed` in one line and the cards are still in the collection.
- Optional: `STUDY_DIR` to move the study folders away from `~/study`.
- An [ElevenLabs](https://elevenlabs.io) API key and a voice — used by `anki-english-vocab` for the word audio and the sentence audio. Export `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` (the id of an American English voice your plan covers) in the shell that runs Claude Code. No voice is built in: without either variable the cards are written without audio, tagged `vocab::incomplete`, and `/anki-english-vocab --repair` completes them once the variables are set. Checked on 2026-10-08: a free plan cannot use a Voice Library voice through the API (`HTTP 402`, `paid_plan_required`); use one of the account's default voices or a paid plan. Checked on 2026-10-13 on a free plan: `Brian` (`nPczCjzI2devNBz1zQrb`) and `Sarah` (`EXAVITQu4vr4xnSDxMaL`) answer, `Rachel` does not.
- The Higgsfield MCP connected to Claude Code — used by `anki-english-vocab` for the image (`mcp__higgsfield__generate_image`, model `gpt_image_2_5`, 4:3). Checked on 2026-10-08: the image comes back as `image/png`, 998,240 bytes (975 KB), and is stored in Anki as downloaded.
- Optional: `ANKI_VOCAB_DECK` to change the vocabulary deck from `English::Vocabulary`.

## Install

```sh
./install.sh              # symlinks skills/<name> into ~/.claude/skills/<name>; safe to run again
./install.sh --uninstall  # removes only the symlinks that point into this repository
```

Install with `install.sh`, not by copying a skill folder: `anki-cards` and `anki-english-vocab` reach `shared/ankiconnect.py` through the symlink, and a copied folder cannot find it.

## Commands

| Command | Does |
| --- | --- |
| `/ingest-source <url \| file.pdf \| file.md> [--dir <study dir>]` | Writes the study folder (`content.md`, `meta.json`) and prints the slug. |
| `/quiz-me <url \| file \| slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]` | Quiz in the browser, answers and keep/drop triage into `results.json`, free answers graded, gap list printed. |
| `/anki-cards <slug> [--resume] [--retry]` | Drafts cards for the `keep` answers, approval page, writes to Anki through AnkiConnect. |
| `/anki-english-vocab <word or expression>[: <sentence>] ... [--deck <name>]` | One `Learn Vocab` card per sense: image, word and word audio on the front; part of speech, definition, PT-BR translation, the sentence and its audio on the back. Asks only when a word is ambiguous or already has a card. |
| `/anki-english-vocab --repair` | Fills the missing image or audio of the cards tagged `vocab::incomplete`. |

The file contracts shared by the three skills are in [`docs/contracts.md`](docs/contracts.md).
