# Card rules

Read before writing `cards.draft.json`. The input is the `keep` list printed by `prepare.py`: one entry per answer to card, with the question, the correct answer, the explanation, what the user answered and the ready-made `source` line.

## One card per answer

- Default: exactly one card per `keep` entry. The `question_id` links them.
- A second card for the same entry only when the answer or the explanation holds a list or a sequence that deserves its own cloze. Never split a single fact into two cards.
- A question already carded (`excluded` in the `prepare.py` output) gets no card. `prepare.py` leaves it out of `keep`.

## One fact per card

- The card asks for one thing: a definition, a number, a name, a cause, a step. If the back needs "and", it is two facts; keep the important one.
- The front is unambiguous and answerable without the quiz: name the subject, the context and the constraint. "What does it use?" is unanswerable; "What does uv use to resolve a package version when no lock file exists?" is.
- Never a yes/no question. Rewrite "Is X true?" into "What/Which/How/Why".
- The back is the answer, short. No restatement of the question. One sentence of context is fine when it makes the answer memorable.
- Do not copy the mcq distractors onto the card. The wrong options exist only in the quiz.

## Basic or cloze

- `basic`: a question on `front`, the answer on `back`. Use it for definitions, names, numbers, causes.
- `cloze`: use it for lists, sequences, ordered steps, and a sentence where one term is the fact. `front` holds the full sentence with the deletion, `back` holds the `Extra` text: one line of context or the explanation, never empty.
- Cloze markup is `{{c1::hidden text}}`. Use `c1` for one deletion, `c1`, `c2`, `c3` for the items of a list so each item is its own review. Do not hide more than four items in one card; split the list.
- The hint form `{{c1::hidden text::hint}}` is allowed when the deletion would otherwise be a guess.

## Source and language

- `source` is copied from the `prepare.py` entry, unchanged. It is never empty and it is not a place for commentary.
- Every card is written in `questions.json.lang` (the `lang` the script prints), including the cloze `Extra`. Do not translate quotes or terms that the source keeps in another language.
- `tags` are exactly `["learn-flow", "src::<slug>"]` on every card.

## Shape of `cards.draft.json`

```json
{
  "slug": "karpathy-intro-to-llms",
  "deck": "Learn",
  "cards": [
    {
      "id": "c1",
      "question_id": "q1",
      "type": "basic",
      "front": "In Karpathy's description, which two files make up a large language model?",
      "back": "The parameters file (the weights) and the run file (the code that runs them).",
      "source": "00:58 — https://youtu.be/zjkBMFhNj_g?t=58",
      "tags": ["learn-flow", "src::karpathy-intro-to-llms"]
    },
    {
      "id": "c2",
      "question_id": "q4",
      "type": "cloze",
      "front": "Training a 70B Llama 2 costs about {{c1::6,000 GPUs}} running for {{c2::12 days}}, roughly {{c3::$2M}}.",
      "back": "Numbers quoted in the talk for Llama 2 70B; the run file is only ~500 lines of C.",
      "source": "07:12 — https://youtu.be/zjkBMFhNj_g?t=432",
      "tags": ["learn-flow", "src::karpathy-intro-to-llms"]
    }
  ]
}
```

- `slug` is the folder name; `deck` is the `deck` printed by `prepare.py`.
- `id` starts at the `first_id` printed by `prepare.py` and counts up: `c6`, `c7`, ... A used id from `cards.json` is never reused.
- Cards follow `questions.json` order (the `keep` list is already in that order).
- No `approved`, `note_id` or `added_at` in the draft; the approval page and `anki.py add` fill them.
- The text must not contain `</script`.

## Worked example

Question `q3` (free): "What is the name of the sampling method where the researcher picks participants by judgement?" Answer: "Purposive sampling". The user typed "convenience sampling", flagged `keep`. Explanation: "Purposive (judgemental) sampling selects the cases most informative for the question; convenience sampling takes whoever is at hand."

Card, one fact, front answerable alone, back short, no yes/no:

```json
{
  "id": "c3",
  "question_id": "q3",
  "type": "basic",
  "front": "Which sampling method picks participants by the researcher's judgement of who is most informative?",
  "back": "Purposive (judgemental) sampling. Convenience sampling takes whoever is at hand.",
  "source": "§ Purposive sampling — https://example.org/methods",
  "tags": ["learn-flow", "src::purposive-sampling-study"]
}
```
