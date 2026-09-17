# File contracts of the learning flow

Every file lives in the study folder `$STUDY_DIR/<slug>/` (default `$STUDY_DIR` is `~/study`). One folder per source. The `slug` is the folder name and the key of every contract below: kebab-case of the title, ASCII, at most 60 characters.

Who writes and who reads each file:

| File | Written by | Read by |
| --- | --- | --- |
| `meta.json` | `ingest-source` | `quiz-me`, `anki-cards` |
| `content.md` | `ingest-source` | `quiz-me` |
| `questions.json` | `quiz-me` (overwritten per run) | `quiz.html`, `quiz-me`, `anki-cards` |
| `results.json` | `quiz.html` through the local server, then graded by `quiz-me` | `quiz-me`, `anki-cards` |
| `cards.draft.json`, `cards.json` | `anki-cards` (`cards.json` is append-only) | `anki-cards`, `quiz-me` (exclusion list) |

Adding a field to a contract is free. Renaming one costs an edit in every skill that reads it. The literal examples below are the ones from `.design/learning-flow.md` and are the reference for every check.

## meta.json

```json
{
  "slug": "karpathy-intro-to-llms",
  "source_type": "youtube | web | pdf | markdown",
  "source": "https://youtu.be/zjkBMFhNj_g",
  "title": "Intro to Large Language Models",
  "lang": "en",
  "fetched_at": "2026-09-16T14:02:00-03:00",
  "words": 9800,
  "duration_s": 3599,
  "outline": [{ "id": "s1", "title": "Chapter title", "anchor": "12:34" }],
  "anki": { "deck": "Learn" }
}
```

- `source_type` is one of `youtube`, `web`, `pdf`, `markdown`.
- `source` is the URL, or the absolute path of the file.
- `lang` is a language code (`en`, `pt`, ...); `und` when unknown.
- `fetched_at` is ISO 8601 with offset.
- `words` is the count of whitespace-separated tokens in `content.md`.
- `duration_s` is present only for `youtube`: the end of the last transcript segment, rounded to seconds.
- `outline` lists `{id, title, anchor}` in document order with ids `s1`...`sN`. It comes from chapters (youtube), `#` and `##` headings (web, markdown) or pages grouped in tens (pdf). The `anchor` value must appear in `content.md` in the form given in the next section.
- `anki.deck` is the default deck for the approval page; `Learn` on a new study. `anki-cards` writes the deck chosen on the page back here after a successful `add`, so the next run of the same study preselects it.

## content.md anchors

The quiz generator reads only `content.md`. Anchors are how a question's `source_ref` is derived, so they travel inside the text.

| `source_type` | Anchor in `content.md` | `source_ref.label` | `source_ref.url` | `outline[].anchor` |
| --- | --- | --- | --- | --- |
| `youtube` | `[mm:ss](https://youtu.be/<id>?t=<seconds>)` at the start of every chapter and at least once every 60 s of transcript | `mm:ss` | `https://youtu.be/<id>?t=<seconds>` | `mm:ss` |
| `pdf` | `<!-- p.N -->` before each page's text | `p.N` | absent | `p.N` of the first page of the group |
| `web` | headings kept as Markdown (`#`, `##`); the heading text is the anchor | `§ <heading>` | `meta.json.source` | the heading text |
| `markdown` | same as `web` | `§ <heading>` | absent | the heading text |

Example, youtube:

```markdown
# Intro to Large Language Models

Source: https://youtu.be/zjkBMFhNj_g

[00:00](https://youtu.be/zjkBMFhNj_g?t=0) Hi everyone. Recently I gave a 30-minute talk on large language models...

[00:58](https://youtu.be/zjkBMFhNj_g?t=58) So what is a large language model really? Well, a large language model is just two files...
```

Example, pdf:

```markdown
<!-- p.1 -->
Abstract. We study...

<!-- p.2 -->
1. Introduction
```

Example, web or markdown:

```markdown
## Purposive sampling

The researchers selected 85 students...
```

## questions.json

```json
{
  "slug": "karpathy-intro-to-llms",
  "generated_at": "2026-09-16T14:05:00-03:00",
  "scope": "all",
  "lang": "en",
  "questions": [{
    "id": "q1",
    "type": "mcq | free",
    "prompt": "...",
    "options": ["...", "...", "...", "..."],
    "answer": "...",
    "accept": ["alternative wording"],
    "hint": "shown on demand, free questions only",
    "explanation": "...",
    "source_ref": { "label": "12:34", "url": "https://youtu.be/zjkBMFhNj_g?t=754" }
  }]
}
```

- `scope` is `"all"` or a list of outline ids, for example `["s1", "s3"]`.
- `generated_at` is ISO 8601 with offset.
- `lang` is the language of the prompts: `meta.json.lang` unless `--lang` was passed.
- `questions` holds 8 or more questions in quiz order; ids are unique.
- `type: mcq`: exactly 4 `options`, `answer` is one of them, no `hint`.
- `type: free`: non-empty `hint` and a non-empty `accept` list of alternative correct wordings; no `options`.
- Every question has a non-empty `explanation` and a `source_ref` whose `label` is copied from an anchor present in `content.md`; `url` follows the anchors table above (absent for `pdf` and `markdown`).
- The mcq count is `round(0.7 × n)` with Python rounding: 15 → 10 mcq and 5 free; 8 → 6 and 2; 20 → 14 and 6.

## results.json

Written by the quiz page through `POST /results`, then updated by `quiz-me` with the grades of the free answers.

```json
{
  "slug": "karpathy-intro-to-llms",
  "submitted_at": "2026-09-16T14:30:00-03:00",
  "answers": [{
    "id": "q1",
    "user_answer": "text or option, null when skipped",
    "skipped": false,
    "guessed": false,
    "hint_used": false,
    "correct": null,
    "grader_note": "filled by quiz-me for free answers",
    "flag": "keep | drop"
  }]
}
```

- One entry per question id of `questions.json`, in the same order.
- `user_answer` is the chosen option or the typed text; `null` when skipped.
- `correct` is `true|false` for mcq at submit time and `null` for free until graded; after grading every entry holds `true|false`.
- `grader_note` is `null` at submit time; after grading it is non-empty for every free answer.
- `flag` is `keep` or `drop`, set on the results page. `keep` is what becomes a card. Defaults on the page: `keep` when the answer is wrong, skipped, guessed, needed the hint, or is a free answer not yet graded; `drop` when the answer is correct and none of those.

## cards.draft.json and cards.json

Owned by `anki-cards`; listed here because `quiz-me` reads `cards.json` as the exclusion list on a re-quiz. Same schema for both; `approved`, `note_id` and `added_at` are filled on the way.

```json
{
  "slug": "karpathy-intro-to-llms",
  "deck": "Learn",
  "cards": [{
    "id": "c1",
    "question_id": "q1",
    "type": "basic | cloze",
    "front": "...",
    "back": "...",
    "source": "12:34 — https://youtu.be/zjkBMFhNj_g?t=754",
    "tags": ["learn-flow", "src::karpathy-intro-to-llms"],
    "approved": true,
    "note_id": 1726500000000,
    "added_at": "2026-09-16T14:40:00-03:00"
  }]
}
```

For `cloze`, `front` holds the `{{c1::...}}` text and `back` the `Extra` field. A card whose `question_id` already carries a non-null `note_id` is in Anki; `quiz-me` tells the generator to avoid the facts of every card in the file.
