# Quiz → Gaps → Anki Learning Flow

Skills for an Agentic learning flow (Claude Code + Anki).

---

## 1. Problem being solved

Pasting an article into a chatbot and asking for cards produces **generic cards**: they cover everything, not what matters to you. The quiz works as a **personal relevance filter**: only what you actually forgot becomes a card. You remain the one who decides what to learn, while the AI handles the repetitive work.

## 2. The flow, structured

```
[Source: PDF / web / YouTube]
        │  (user has already read/watched it)
        ▼
① Source-specific extraction  ──► normalized text in markdown
        ▼
② "quiz me" skill ──► quiz.html ──► opens in browser
        ▼
③ User answers ──► score + list of misses
        ▼  (manual: user takes the misses back to Claude)
④ Anki skill ──► cards only for the gaps ──► written directly to Anki
```

### Components

1. **Source adapters**: PDF (read directly), web (fetch + cleanup - Python script using `defuddle`), YouTube (Python script using `youtube-transcript-api`, with the link at the top). `transcripts.json` looks like the output of such a script.
2. **Quiz generator**: source-agnostic. Takes text/markdown, returns a self-contained HTML file.
3. **Quiz UI**: answer questions, see the score, see the misses.
4. **Card generator**: takes the gaps and creates cards in Anki.

## 3. Weaknesses and improvements

| # | Weakness in his flow | Improvement |
|---|---|---|
| 1 | **Manual feedback loop**: you read the score and retype the misses into Claude. This is the biggest remaining friction. | The HTML produces a `results.json`. Three ways to return it: a "Copy results" button (simple), a file download, or a minimal local server that receives a POST and writes the file for Claude to read (zero friction). |
| 2 | Multiple choice measures **recognition**, but Anki trains **active recall**. Correct answers by elimination hide gaps. | Mix in free-response questions, graded by you or by Claude afterwards. |
| 3 | Only wrong answers become candidates. Correct **guesses** go unnoticed. | Ask for confidence on each question: "knew it / guessed / wrong". Guesses also become candidates. |
| 4 | Missing an item does not mean it **matters** to you. This reintroduces the generic-card problem. | Add a triage step: mark ⭐ what you want to remember (even if answered correctly) and ✗ what to skip. |
| 5 | Questions and cards lose their **origin**. | Each question carries a `source_ref` (page, section, YouTube timestamp). The card inherits it, like the "Source" field he already used (10:20). |
| 6 | Writing "directly to the Anki database" is risky: editing the `collection.anki2` SQLite file while Anki is open can corrupt the collection. | Use **AnkiConnect** (add-on, `localhost:8765`): `addNotes`, `findNotes`, `createDeck`. |
| 7 | Nothing prevents **duplicate cards** across sessions. | Call `findNotes` before creating and skip what already exists. |
| 8 | Card quality rules are implicit. | Put rules in the skill: one fact per card, unambiguous front, cloze for lists, no yes/no questions. **Show the cards for approval** before writing them. |
| 9 | Each source type tends to become its own skill. | A **single intermediate contract** (`content.md` + `meta.json`). Only the adapter changes per source; quiz and card generation stay the same for all. |

## 4. Suggested architecture for custom skills

```
skills/
├── learn-from/            # orchestrator: /learn <url|file>
├── ingest/           # detects source type → adapter
│   └── scripts/ {pdf, web, youtube}.py
├── quiz-me/             # content.md → questions.json → quiz.html → open
│   └── assets/quiz-template.html   # fixed template; Claude only injects the JSON
└── anki-flashcards/             # results.json → draft cards → approval → AnkiConnect
```

Per-study folder: `~/study/<slug>/{content.md, meta.json, questions.json, quiz.html, results.json, cards.json}`

**Use a fixed HTML template** instead of "vibe coding" the HTML every time: fewer tokens, a consistent UI, and no random bugs. Claude only generates `questions.json`.

### Minimal data contracts

```json
// questions.json
[{ "id": "q1", "type": "mcq|free", "prompt": "...", "options": ["..."],
   "answer": "...", "explanation": "...", "source_ref": "p.4 §2.1 | https://youtu.be/X?t=382" }]

// results.json
[{ "id": "q1", "user_answer": "...", "correct": false,
   "confidence": "guessed", "flag": "star|skip|null" }]
```

### Human-in-the-loop checkpoints

1. Read the source first.
2. Answer the quiz.
3. Triage the gaps.
4. Approve the cards.

## 6. Open decisions

1. **Feedback loop**: copy button (simple) or local server (automatic)? local server
2. **Question types**: multiple choice only, or mixed with free response? mixed with a hidden tip when it is a free response
3. **Free-response grading**: self-graded or graded by Claude? by claude
4. **Anki integration**: AnkiConnect (recommended) or `.txt` import file? AnkiConnect
5. **Obsidian**: save `content.md` and timestamped summaries to the vault? We'll not use Obsidian here
6. **Quiz scope**: the whole source or selected sections only (useful for 3-hour videos)? both, it must ask user
