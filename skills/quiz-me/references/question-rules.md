# Question rules

Read this before writing `questions.json`. `build_quiz.py` enforces the shape rules mechanically; the quality rules are yours to apply.

## Count and mix

- 15 questions by default; 8 when `meta.json.words` is under 1,500. `--n` overrides either. `preflight.py` prints the final `n`, `mcq` and `free` counts: use them as printed, do not recompute.
- 70% multiple choice (`mcq`), 30% free response (`free`). The mcq count is `round(0.7 × n)` with Python rounding (15 → 10 and 5; 8 → 6 and 2; 20 → 14 and 6).
- Order the questions as the source presents the material. Interleave the free questions; do not stack them at the end.

## One fact per question

- Each question tests exactly one fact, definition, number, name, step or relation stated in the source. No compound questions ("what and why").
- The `answer` must be verifiable from `content.md`. Never ask about things the source does not state.
- No yes/no questions, no "which is NOT", no "all of the above".
- Prefer facts the reader could plausibly forget: numbers, names, mechanisms, contrasts, sequences. Skip trivia that carries nothing (the speaker's greeting, the date of the recording).
- Spread the questions across the whole scope. Do not draw five questions from the same paragraph.

## Multiple choice (`mcq`)

- Exactly 4 `options`; `answer` is copied verbatim from one of them.
- Distractors are plausible: same category, same magnitude, same grammatical form as the answer. A number question has four numbers; a name question has four names from the same domain.
- No distractor is trivially wrong, and none is a near-synonym of the answer.
- Options are short (a few words, one line). Long option text goes into the prompt instead.
- Do not include `hint` or `accept` on mcq questions.

## Free response (`free`)

- The prompt asks for a short answer: a term, a name, a number, a one-line definition. Not an essay.
- `hint` is non-empty and narrows without giving the answer away (first letter, category, a related concept).
- `accept` is a non-empty list of alternative correct wordings: synonyms, abbreviations, the term in the other language when the source mixes two. Do not include wrong or partial answers.
- No `options` on free questions.

## Explanation

- `explanation` is non-empty on every question: one or two sentences saying why the answer is right, in the words of the source. For mcq, mention what the strongest distractor confuses.

## source_ref

- Every question carries `source_ref` with a `label` copied character for character from an anchor present in `content.md`: `mm:ss` (youtube), `p.N` (pdf) or `§ <heading>` (web, markdown). Pick the anchor closest before the passage that states the fact.
- `url`: for `youtube`, the url of that anchor (`https://youtu.be/<id>?t=<seconds>`); for `web`, `meta.json.source`; absent for `pdf` and `markdown`.
- With `scope` as a list of outline ids, every `label` must lie inside one of the chosen sections. `preflight.py --sections` prints the allowed labels per section.

## Language

- Prompts, options, answers, hints and explanations are in `meta.json.lang`, the language of the source, unless `--lang xx` was passed; then everything is in that language and `questions.json.lang` is `xx`.
- Keep technical terms as the source writes them even when translating the prompt.

## Re-quiz: exclusion list

- When `preflight.py` prints a non-empty `exclude` list (cards already made from this source), do not ask about the fact on any of those cards. Ask about other facts from the same scope. If the scope is exhausted, ask about finer details of the same passages rather than repeating a carded fact.

## Shape of `questions.json`

```json
{
  "slug": "<folder name>",
  "generated_at": "<generated_at printed by preflight.py>",
  "scope": "all",
  "lang": "en",
  "questions": [
    {
      "id": "q1",
      "type": "mcq",
      "prompt": "How many participants were included in the study's sample?",
      "options": ["50", "75", "85", "120"],
      "answer": "85",
      "explanation": "The sample held 85 students selected by purposive sampling; 50 and 120 are the class sizes mentioned earlier.",
      "source_ref": { "label": "p.4" }
    },
    {
      "id": "q2",
      "type": "free",
      "prompt": "What sampling technique did the researchers use to select the 85 students?",
      "answer": "Purposive sampling",
      "accept": ["Purposive", "Purposeful sampling"],
      "hint": "A non-probability technique where participants are chosen on purpose for their characteristics.",
      "explanation": "The methods section states that participants were chosen by purposive sampling because they had used AI tools during the semester.",
      "source_ref": { "label": "p.5" }
    }
  ]
}
```

`scope` is `"all"` or the list of chosen outline ids, for example `["s1", "s3"]`. Ids are `q1`...`qN` in order. The full contract, with the youtube and web variants of `source_ref`, is in `docs/contracts.md` at the repository root.

## Grading free answers

Read this when `results.json` arrives and holds free answers with `correct: null`.

- Compare `user_answer` with `answer` and every entry of `accept`. Judge meaning, not wording: synonyms, abbreviations, a different word order, spelling slips and a missing article are all correct.
- Mark `false` when a required element is missing (the number is wrong, the name is a different person, the mechanism is reversed), when the answer is a broader category than asked ("a sampling method" for "purposive sampling"), or when it hedges between two candidates.
- `grader_note` is one sentence: what matched, or what is missing. Never empty.
- Skipped free answers need no grade: `report.py` marks them `false` with the note `Skipped.`
