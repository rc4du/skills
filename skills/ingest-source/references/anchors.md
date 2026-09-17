# Anchor rules per source type

`content.md` is the only file the quiz generator reads, so the anchors that make a question's `source_ref` clickable travel inside the text. Every `meta.json.outline[].anchor` must appear in `content.md` in the form below; otherwise quiz-me's preflight lists the item under `missing_outline_anchors` and `--sections` cannot find its line range. `ingest.py` applies every rule here. This file exists to check its output, or to write a study folder by hand for a source the script cannot fetch. The full `meta.json` contract lives in the repository's `docs/contracts.md`.

| `source_type` | Anchor in `content.md` | `outline[].anchor` | `outline[].title` | quiz-me `source_ref.label` | `source_ref.url` |
| --- | --- | --- | --- | --- | --- |
| `youtube` | `[mm:ss](https://youtu.be/<id>?t=<seconds>)` | `mm:ss` of the chapter start | chapter title, or `mm:ss` without chapters | `mm:ss` | that anchor's URL |
| `web` | Markdown headings kept | heading text | heading text | `§ <heading>` | `meta.json.source` |
| `pdf` | `<!-- p.N -->` before each page | `p.N` of the group's first page | `Pages 1-10` | `p.N` | absent |
| `markdown` | Markdown headings kept | heading text | heading text | `§ <heading>` | absent |

## youtube

- `content.md` opens with `# <title>`, a blank line, `Source: https://youtu.be/<id>`. `meta.json.source` is that canonical URL whatever form the user pasted, so the same video always reuses its folder.
- One anchor at every chapter start, using the chapter's own start time rather than the nearest transcript segment, so the outline anchor always matches. A `## <chapter title>` line precedes it.
- After a chapter anchor, a new anchor starts whenever the transcript since the last anchor exceeds 60 s. The label and the `t=` value are the same instant; `mm:ss` counts total minutes (`72:15`, not `1:12:15`).
- No chapters (yt-dlp returns none): one outline item every 10 minutes from `00:00`, titled with its `mm:ss`, no `##` lines.
- `duration_s` is the end of the last transcript segment rounded to seconds. `lang` is the transcript's language code; the transcript chosen is the spoken language (declared by the video, else the language of the automatic captions), a manual caption track before a generated one.

Example:

```markdown
# [1hr Talk] Intro to Large Language Models

Source: https://youtu.be/zjkBMFhNj_g

## Intro: Large Language Model (LLM) talk

[00:00](https://youtu.be/zjkBMFhNj_g?t=0) hi everyone so recently I gave a 30-minute talk on large language models ...

## LLM Inference

[00:20](https://youtu.be/zjkBMFhNj_g?t=20) let's begin first of all what is a large language model really well a large language model is just two files ...

[01:17](https://youtu.be/zjkBMFhNj_g?t=77) models that you might be familiar with for example if you're using chat GPT ...
```

`meta.json.outline`: `[{"id": "s1", "title": "Intro: Large Language Model (LLM) talk", "anchor": "00:00"}, {"id": "s2", "title": "LLM Inference", "anchor": "00:20"}, ...]`, `duration_s: 3590`.

## web

- `defuddle parse <url> --markdown --json` supplies `content` (Markdown), `title` and `language`; `content.md` is that Markdown as is, no title line added. `lang` is `und` when defuddle reports none.
- Every `#` or `##` heading outside a code fence is one outline item; `anchor` and `title` are the heading text. Deeper headings stay in the text and are valid `source_ref` labels too, they are just not outline items.
- quiz-me's label is `§ ` plus the heading text, so the heading text must be kept exactly (trailing `#` marks and surrounding spaces stripped).

Example:

```markdown
## Highlights

- A single tool to replace `pip`, `pip-tools`, `pipx`, `poetry`, `pyenv`, `twine`, `virtualenv`, and more.

## Installation

Install uv with our standalone installers:
```

`meta.json.outline`: `[{"id": "s1", "title": "Highlights", "anchor": "Highlights"}, {"id": "s2", "title": "Installation", "anchor": "Installation"}]`.

## pdf

- `<!-- p.N -->` on its own line before each page's text, from `p.1`, one marker per page even when the page is empty.
- Pages are grouped in tens: `s1` is `Pages 1-10` with `anchor: "p.1"`, `s2` is `Pages 11-20` with `p.11`, the last group ends at the last page (`Pages 21-23`; a single page is `Page 21`).
- `title` is the PDF metadata title, else the file stem. `lang` is `und`. Zero extractable characters over the whole file is exit 3 (scanned PDF).

Example:

```markdown
<!-- p.1 -->
Abstract. We study...

<!-- p.2 -->
1. Introduction
```

`meta.json.outline`: `[{"id": "s1", "title": "Pages 1-10", "anchor": "p.1"}, {"id": "s2", "title": "Pages 11-20", "anchor": "p.11"}, {"id": "s3", "title": "Pages 21-23", "anchor": "p.21"}]`.

## markdown

- `.md`: the file is copied byte for byte; the outline is built from its `#` and `##` headings as for web; `title` is the first `#` heading, else the file stem.
- `.txt`: copied byte for byte, `source_type: markdown`, `outline: []`, `title` is the file stem. quiz-me then quizzes the whole file (no scope picker).
- `lang` is `und` for both; quiz-me writes the questions in the language of the text.

Example:

```markdown
# Purposive sampling notes

## Purposive sampling

The researchers selected 85 students...
```

`meta.json.outline`: `[{"id": "s1", "title": "Purposive sampling notes", "anchor": "Purposive sampling notes"}, {"id": "s2", "title": "Purposive sampling", "anchor": "Purposive sampling"}]`.

## Checking a folder by hand

Run quiz-me's preflight on the slug and look at `missing_outline_anchors` (must be `[]`) and `anchor_count` (youtube: at least `duration_s / 60`):

```bash
~/.claude/skills/quiz-me/scripts/preflight.py <slug>
```
