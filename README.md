# skills

Claude Code skills for a read → quiz → gaps → Anki learning flow. A card is made only for what you actually forgot or chose to keep.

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
- Anki with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on, code `2055492159` — used by `anki-cards`.
  Install it with Tools > Add-ons > Get Add-ons..., paste the code, restart Anki and leave it open on your profile. Checked on 2026-09-16: the first request from `anki.py` is granted without a dialog and without an API key. If you set `apiKey` in the add-on config, export `ANKICONNECT_API_KEY` in the shell that runs Claude Code. `sync` after adding cards needs an AnkiWeb login inside Anki; without it the skill reports `sync failed` in one line and the cards are still in the collection.
- Optional: `STUDY_DIR` to move the study folders away from `~/study`.

## Install

```sh
./install.sh              # symlinks skills/<name> into ~/.claude/skills/<name>; safe to run again
./install.sh --uninstall  # removes only the symlinks that point into this repository
```

## Commands

| Command | Does |
| --- | --- |
| `/ingest-source <url \| file.pdf \| file.md> [--dir <study dir>]` | Writes the study folder (`content.md`, `meta.json`) and prints the slug. |
| `/quiz-me <url \| file \| slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]` | Quiz in the browser, answers and keep/drop triage into `results.json`, free answers graded, gap list printed. |
| `/anki-cards <slug> [--resume] [--retry]` | Drafts cards for the `keep` answers, approval page, writes to Anki through AnkiConnect. |

The file contracts shared by the three skills are in [`docs/contracts.md`](docs/contracts.md).
