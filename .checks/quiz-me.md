# quiz-me

Sources:

- `.tasks/quiz-me.md` - **binding**: the record of decision; 25 criteria in 6 slices, the Observable and Surface tables, the Decided table (four contracts, the checkpoint pattern, the frontmatter shape), the Unresolved table with its "Until answered" defaults, all nine built as written
- `.design/learning-flow.md` - **binding**: Journey steps 2-7, States "Short source / Long source", "Abandoned quiz", "Everything correct, nothing starred", "Re-quiz of the same source", Decisions "Feedback loop", "Question types", "Free grading", "Confidence", "Hint semantics", "Triage", "Quiz scope", "Abandoned quiz", "Re-quiz", "Language", "Skill invocation flags", and the literal `meta.json` / `questions.json` / `results.json` examples C48 compares against
- `.design/learning-flow.md` → Shape → Reference UI - **binding for the interface**: question view (`QUESTION i OF N`, prompt as heading, four options full-width in a 2×2 grid, `SUBMIT`, `SKIP →`, the answer band, `← PREVIOUS` / `NEXT QUESTION →`) and results view (`Quiz Results`, `YOUR SCORE`, `QUESTION BREAKDOWN`, `SELECT ALL`, `<k> of <N> selected`, per-question checkbox, badge, `Your answer:`, `Correct answer:`); the added `I GUESSED`, `SHOW HINT`, pending count and `FINISH NOW`. Colours and type are approximate by the source's own words and are not checked
- `docs/contracts.md` - the contracts file criterion 23 names; the `results.json` defaults it states for a free answer not yet graded match Unresolved 1
- conversation, 2026-09-23, after round 1 - Carlos accepted the resume limit the Verifier raised as a divergence between criteria 15 and 18 and amended criterion 18 in `.tasks/quiz-me.md`: answers come back when the resumed server gets the old port; on another port they start empty. He kept the profile at `light` and asked for the round-1 test gaps to be closed
- `.checks/ingest-source.md`, `.checks/anki-cards.md` - already proven: Step 0 (raw source → `ingest-source`, ingest-source C24), the yes → `anki-cards` invocation (anki-cards C34), `/results` written as posted (anki-cards C44) and the byte-identical server copy (anki-cards C18)

## Out of scope

- The question text Claude writes - its wording, one-fact discipline, distractor quality, the language of the prompts and the judgement behind each free-answer grade are LLM output inside a session. The proofs cover what makes them checkable: the numbers `preflight.py` prints, the `build_quiz.py` gate every `questions.json` must pass before a page exists, `report.py`'s refusal to report while a free answer lacks a grade, and the instructions in `SKILL.md` and `question-rules.md`. That the count written equals the `n` printed rests on `SKILL.md` alone: `build_quiz.py` takes `<folder>` only (Observable table) and cannot know `--n`
- Raw sources and the yes → `/anki-cards` hand-off - proven by the ingest-source and anki-cards checklists (Sources)
- `RETAKE QUIZ`, `NEW QUIZ`, `CSV`, `LLM REVIEW`, `ANKI CARDS`, the file picker, colours, fonts and spacing - task Out of scope; Reference UI values are approximate
- A resumed quiz on a different port - `localStorage` belongs to the origin, so `--resume` restores the answers only when the new server gets the same port as the old one; criterion 15 fixes "first free port at or above 8000", so this holds whenever the ports below it are as they were. Accepted by Carlos 2026-09-23 as criterion 18 amended (Sources)

## Landing

Touches `skills/quiz-me/scripts/build_quiz.py` (embed without `.strip()`, so the embedded text is the file), both byte-identical copies of `serve_and_wait.py` (Unresolved 6 on `/results`), and a new proof runner `tests/test_quiz_me.py` copying `tests/test_anki_cards.py`: a PEP 723 script running pytest on itself, scripts run as `sys.executable` subprocesses, `serve_and_wait.py --no-browser`, system Chrome through Playwright.

- Nothing in this change is hard to reverse. Unresolved 6's default ("no lock; the first valid POST wins, the other waits until timeout") is built on `/results` as: the server records `results.json`'s `(mtime_ns, size)` when it starts and answers a valid POST with `400 {"error": ...}` when the file has changed since, so a second server for the same slug keeps waiting and cannot overwrite the first result. Rejected: the baseline, where the second valid POST overwrites `results.json` - the *last* POST wins, the opposite of the written default. `/approve` keeps its own rule (anki-cards Landing); the page already shows a `400` as `Rejected: <error>`
- Forced by the source, not chosen: a submitted free answer shows the band `Pending review` and the badge `PENDING` - criterion 10 names `Correct!` / `Incorrect` / `Skipped`, and the page cannot grade prose (Decision "Free grading"); the last question's forward button reads `RESULTS →` and opens the results view, since there is no next question; "all preselected" in criterion 6 is `all` as the first option marked recommended, the preselection AskUserQuestion offers

## Checks

Proof runner: `tests/test_quiz_me.py` is a PEP 723 script that runs pytest on itself, so every proof is `uv run --script tests/test_quiz_me.py -k <test>`; nothing is installed globally. Scripts run as `sys.executable <script>` subprocesses against study folders in `tmp_path` with `STUDY_DIR` pointed there. Proofs marked *browser* drive the system Google Chrome headless through Playwright against the real `serve_and_wait.py`, at a 1280×900 viewport.

### S1 - Questions from a study folder (crit. 1-5, Unresolved 3) · 6 files · 36 KB · ~9k

**C1** (crit. 1) - For a study with `meta.json.words` 1,500 and for one with 9,800, `preflight.py <slug>` exits 0 and prints `n: 15`, `mcq: 10`, `free: 5`, `scope: "all"`, `slug` equal to the folder name, `quiz_lang` equal to `meta.json.lang`, and `generated_at` in ISO 8601 with offset
Proof: `uv run --script tests/test_quiz_me.py -k test_c01_default_count`

**C2** (crit. 2, 3) - With `words` 1,499, `preflight.py` prints `n: 8`, `mcq: 6`, `free: 2`; with `--n 20` it prints `n: 20`, `mcq: 14`, `free: 6` for both 1,499 and 9,800 words
Proof: `uv run --script tests/test_quiz_me.py -k test_c02_short_count_and_n_flag`

**C3** (crit. 1, 3) - `SKILL.md` Step 3 writes `questions.json` with `slug` the folder name, `generated_at` from preflight, `scope`, `lang` = `quiz_lang`, and exactly `n` questions of which `mcq` are `mcq` and `free` are `free`, and Step 1 tells Claude to use the counts as printed
Proof: `uv run --script tests/test_quiz_me.py -k test_c03_generation_step`

**C4** (crit. 3) - `build_quiz.py <folder>` exits 0 and prints the `quiz.html` path for a valid 8-question file in each source type: youtube with `source_ref.url` equal to the anchor's `https://youtu.be/<id>?t=<s>`, web with `url` equal to `meta.json.source`, pdf (`p.N`) and markdown (`§ <heading>`) with no `url` (4 cases)
Proof: `uv run --script tests/test_quiz_me.py -k test_c04_valid_questions_accepted`

**C5** (crit. 1, 3) - `build_quiz.py` exits 1 with one stderr line starting `questions.json invalid:` and writes no `quiz.html` for each of 16 contract breaks: `slug` not the folder name, `generated_at` without offset, 5 mcq in 8 questions, an mcq with 3 options, an mcq `answer` outside its options, an mcq with a `hint`, a free question with an empty `hint`, a free question without `accept`, a free question with `accept: []`, an empty `explanation`, a missing `source_ref`, a `label` that is not an anchor of `content.md`, a youtube `url` other than the anchor's, a web `url` other than `meta.json.source`, a pdf `url`, a markdown `url`
Proof: `uv run --script tests/test_quiz_me.py -k test_c05_contract_breaks_rejected`

**C6** (crit. 4) - With `meta.json.lang` `en`, `preflight.py --lang pt` prints `quiz_lang: "pt"` and without the flag `quiz_lang: "en"`; `question-rules.md` puts every prompt in `meta.json.lang` unless `--lang` was passed, and then in that language with `questions.json.lang` equal to it
Proof: `uv run --script tests/test_quiz_me.py -k test_c06_lang`

**C7** (crit. 5) - With `cards.json` holding two cards, `preflight.py` prints `exclude` with one entry per card carrying its `question_id`, `type`, `front` and `back`, and `SKILL.md` Step 3 tells the generator not to ask about the facts on those cards
Proof: `uv run --script tests/test_quiz_me.py -k test_c07_exclusion_list`

**C8** (crit. 5) - On a folder already holding `cards.json`, `quiz.html` and `results.json`, a scripted run (`preflight.py`, a new `questions.json`, `build_quiz.py`, `serve_and_wait.py` with one valid POST, `report.py`) replaces `quiz.html` and `results.json` with the new ones, `cards.json` is byte-identical afterwards, and `SKILL.md` Step 3 states that it overwrites `questions.json` and never writes `cards.json`
Proof: `uv run --script tests/test_quiz_me.py -k test_c08_requiz_overwrites_and_keeps_cards`

**C9** (Unresolved 3) - With `STUDY_DIR` unset and `HOME` a temporary folder, `preflight.py missing-slug` exits 1 with one stderr line containing `<HOME>/study/missing-slug`, prints nothing on stdout and creates nothing; `SKILL.md` Step 1 stops on exit 1
Proof: `uv run --script tests/test_quiz_me.py -k test_c09_missing_folder`

### S2 - Scope for long sources (crit. 6-8, Unresolved 5) · 4 files · 28 KB · ~7k

**C10** (crit. 6) - `preflight.py` prints `ask_scope: true`, `scope: "all"` and `outline` holding every outline item as `{id, title}` for `words` 6,001 with no `duration_s`, and for `words` 2,000 with `duration_s` 1,801
Proof: `uv run --script tests/test_quiz_me.py -k test_c10_long_source_asks`

**C11** (crit. 7) - `preflight.py` prints `ask_scope: false` and `scope: "all"` for `words` 6,000 with `duration_s` 1,800, and for `words` 1,499 with no `duration_s`
Proof: `uv run --script tests/test_quiz_me.py -k test_c11_short_source_does_not_ask`

**C12** (crit. 6) - `SKILL.md` Step 2 asks exactly one AskUserQuestion only when `ask_scope` is `true`, puts every outline item in it as `<id> <title>`, offers `all` first marked recommended, keeps `scope` `"all"` on `all` and takes the list `preflight.py --sections <ids>` prints for typed ids, and asks nothing when `ask_scope` is `false`
Proof: `uv run --script tests/test_quiz_me.py -k test_c12_scope_question_step`

**C13** (crit. 8, Unresolved 5) - `preflight.py --sections 1,3` and `--sections s1,s3` both print `ask_scope: false`, `scope: ["s1", "s3"]` and, per chosen section, its line range and the anchor labels inside it; `--sections 9` exits 1 with one stderr line naming `9`
Proof: `uv run --script tests/test_quiz_me.py -k test_c13_sections_flag`

**C14** (crit. 8) - With `scope: ["s1", "s3"]`, `build_quiz.py` accepts `source_ref` labels at `s1`'s anchor, inside `s1`, at `s3`'s anchor and inside `s3`, and rejects (exit 1, `outside the chosen sections`) a label at `s2`'s anchor, one inside `s2` and one inside `s4`
Proof: `uv run --script tests/test_quiz_me.py -k test_c14_labels_inside_sections`

### S3 - The quiz page (crit. 9-14, Unresolved 1, 8, 9) · 2 files · 27 KB · ~7k

**C15** (crit. 9) - `quiz.html` contains no `<script src`, `<link href`, `@import` or `url(`, and the text of `<script id="quiz-data" type="application/json">` equals `questions.json` character for character
Proof: `uv run --script tests/test_quiz_me.py -k test_c15_single_file_verbatim`

**C16** (crit. 9) - Served by `serve_and_wait.py` and opened in the browser, the page requests nothing but `quiz.html` through a whole quiz (options, free input, `SHOW HINT`, `I GUESSED`, SKIP, `RESULTS →`, `FINISH NOW`, the results view), and SUBMIT sends one POST to `/results`
Proof: `uv run --script tests/test_quiz_me.py -k test_c16_no_other_request` *(browser)*

**C17** (Unresolved 9) - `build_quiz.py` exits 1 with one stderr line and writes no `quiz.html` when `questions.json` is missing, and when it is not JSON
Proof: `uv run --script tests/test_quiz_me.py -k test_c17_missing_or_broken_questions`

**C18** (crit. 10) - On an open mcq question the page shows `QUESTION 1 OF 8`, the prompt as a heading, four option buttons in two rows of two that together span the card's width, `I GUESSED` directly beside `SUBMIT`, `SKIP →`, `← PREVIOUS` and `NEXT QUESTION →`, and no `Correct answer`, explanation or marked option
Proof: `uv run --script tests/test_quiz_me.py -k test_c18_mcq_question_view` *(browser)*

**C19** (crit. 10) - On an open free question the page shows a text input and `SHOW HINT`; the hint text appears only after `SHOW HINT`, and neither `answer`, any `accept` entry nor the explanation is visible before SUBMIT
Proof: `uv run --script tests/test_quiz_me.py -k test_c19_free_question_view` *(browser)*

**C20** (crit. 10) - After SUBMIT on the right option the band reads `Correct!`, on a wrong option `Incorrect`, after SKIP `Skipped`, after SUBMIT on a free question `Pending review`; each band carries `Correct answer: <answer>` (free: `<answer> OR <accept 1> OR <accept 2>`) and the explanation, and `I GUESSED` is disabled in all of them (5 cases: SKIP on an mcq and on a free question)
Proof: `uv run --script tests/test_quiz_me.py -k test_c20_answer_band` *(browser)*

**C21** (crit. 10) - `NEXT QUESTION →` on questions 1-7 opens the next one, `← PREVIOUS` opens the one before and is disabled on question 1, and question 8's forward button reads `RESULTS →` and opens the results view
Proof: `uv run --script tests/test_quiz_me.py -k test_c21_navigation` *(browser)*

**C22** (crit. 11) - `localStorage["quiz:<slug>"]` changes after each of: choosing an option, typing a free answer, SUBMIT, SKIP, `SHOW HINT`, `I GUESSED`; after a reload the page shows the same question number and every recorded answer (chosen option, band, typed text, hint shown, guessed on)
Proof: `uv run --script tests/test_quiz_me.py -k test_c22_local_storage_restore` *(browser)*

**C23** (crit. 12) - For 8 questions (6 mcq: 4 right, 1 wrong, 1 skipped; 2 free answered), the results view shows `Quiz Results`, `YOUR SCORE`, `4 / 6`, `67% · 1 skipped`, `2 free answers pending review`, `QUESTION BREAKDOWN`, `SELECT ALL`, `5 of 8 selected`, and per question a checkbox, `Question i`, its badge (`CORRECT` / `INCORRECT` / `SKIPPED`, `PENDING` for free), `Your answer: <answer or Skipped>` and `Correct answer: <answer>`; `<k> skipped` counts skipped free questions too (`17% · 7 skipped` after `FINISH NOW` with only question 1 answered)
Proof: `uv run --script tests/test_quiz_me.py -k test_c23_results_view` *(browser)*

**C24** (crit. 12, Unresolved 1) - The keep checkbox starts checked for a wrong mcq, a skipped mcq, a right mcq marked guessed, a free answer with the hint used and a free answer with neither (not yet graded), and unchecked for a right mcq with neither guess nor hint (6 cases)
Proof: `uv run --script tests/test_quiz_me.py -k test_c24_default_flags` *(browser)*

**C25** (crit. 12) - Unchecking a row lowers `<k> of 8 selected` by one; checking `SELECT ALL` makes it `8 of 8 selected` with every row checked, and unchecking it `0 of 8 selected`
Proof: `uv run --script tests/test_quiz_me.py -k test_c25_selection_counter` *(browser)*

**C26** (crit. 12) - The results view's buttons are `FINISH NOW` while a question is unanswered and `SUBMIT`, and nothing else
Proof: `uv run --script tests/test_quiz_me.py -k test_c26_results_actions` *(browser)*

**C27** (crit. 13) - `FINISH NOW` clicked on the question view with only question 1 answered opens the results view with questions 2-8 badged `SKIPPED`, and the posted body carries `skipped: true`, `user_answer: null` for them and question 1's answer unchanged; the same from the results view reached through `RESULTS →`
Proof: `uv run --script tests/test_quiz_me.py -k test_c27_finish_now` *(browser)*

**C28** (crit. 14) - SUBMIT POSTs to `/results` a body with exactly the keys `slug`, `submitted_at`, `answers`; `submitted_at` in ISO 8601 with offset; one entry per question id in question order with exactly `id`, `user_answer` (`null` when skipped), `skipped`, `guessed`, `hint_used`, `correct` (`true|false` for mcq, `null` for free), `grader_note: null` and `flag` as shown on the page, including a row the user unchecked
Proof: `uv run --script tests/test_quiz_me.py -k test_c28_post_body` *(browser)*

**C29** (Unresolved 8) - With the server gone, SUBMIT shows `Server closed. Run /quiz-me --resume <slug>` and `localStorage["quiz:<slug>"]` still holds every answer
Proof: `uv run --script tests/test_quiz_me.py -k test_c29_server_closed_message` *(browser)*

### S4 - The local server (crit. 15-19, Unresolved 2, 6) · 5 files · 51 KB · ~13k

**C30** (crit. 15) - `serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200` prints `http://127.0.0.1:<port>/quiz.html` as its only stdout line, with `<port>` the first free port at or above 8000 (one taken port is skipped), and listens on `127.0.0.1` only
Proof: `uv run --script tests/test_quiz_me.py -k test_c30_bind_and_url`

**C31** (crit. 15) - Without `--no-browser`, the server opens the printed URL exactly once in the default browser (`BROWSER` pointed at a recording script)
Proof: `uv run --script tests/test_quiz_me.py -k test_c31_opens_browser`

**C32** (crit. 15) - The server answers `200` for `quiz.html` and `404` for a file beside the folder requested as `/../<name>` and `/%2e%2e/<name>`, and for a sub-folder listing
Proof: `uv run --script tests/test_quiz_me.py -k test_c32_serves_only_the_folder`

**C33** (crit. 16) - A POST to `/results` whose `slug` is the folder name and whose `answers` hold one entry per question id is answered `200`, `results.json` holds the posted body (equal as JSON; the server writes it re-indented), and the server exits 0
Proof: `uv run --script tests/test_quiz_me.py -k test_c33_valid_post`

**C34** (Unresolved 2) - Each of 7 invalid POSTs (not JSON, a JSON array, `slug` of another folder, `answers` not a list, one id missing, one id twice, one unknown id) is answered `400` with a non-empty `error`, leaves `results.json` absent, and the server keeps waiting: a valid POST afterwards is answered `200`
Proof: `uv run --script tests/test_quiz_me.py -k test_c34_invalid_posts`

**C35** (crit. 17) - With no valid POST, `--timeout 2` exits 2 within 6 s and writes no `results.json`; `SKILL.md` Step 6 prints `/quiz-me --resume <slug>` on exit 2
Proof: `uv run --script tests/test_quiz_me.py -k test_c35_timeout`

**C36** (crit. 18) - `preflight.py --resume <slug>` prints `resume: true` and leaves `questions.json` and `quiz.html` byte-identical, exits 1 with `nothing to resume` when `quiz.html` is absent, and `SKILL.md` Step 1 jumps to Step 5 on `resume: true`
Proof: `uv run --script tests/test_quiz_me.py -k test_c36_resume_regenerates_nothing`

**C37** (crit. 18 as amended) - After the server exits and a new one serves the same folder on the same origin, the reopened page shows the question number and the answers recorded before
Proof: `uv run --script tests/test_quiz_me.py -k test_c37_resume_restores_answers` *(browser)*

**C38** (crit. 19) - Two servers for two slugs at once hold different ports; each page's only `localStorage` key is `quiz:<its slug>`, and each valid POST writes its own folder's `results.json`
Proof: `uv run --script tests/test_quiz_me.py -k test_c38_two_slugs_at_once` *(browser)*

**C39** (Unresolved 6) - Two servers on one folder: a valid POST to the first is answered `200` and it exits 0; the second is still running, answers a valid POST `400`, leaves `results.json` byte-identical, and keeps waiting
Proof: `uv run --script tests/test_quiz_me.py -k test_c39_same_slug_first_post_wins`

**C40** (Landing: shared server) - `skills/anki-cards/scripts/serve_and_wait.py` is byte-identical to `skills/quiz-me/scripts/serve_and_wait.py`
Proof: `uv run --script tests/test_quiz_me.py -k test_c40_server_copies_identical`

**C57** (crit. 15, 17; round-1 gap) - `SKILL.md` Step 5 runs `serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200` with `run_in_background: true`
Proof: `uv run --script tests/test_quiz_me.py -k test_c57_serve_step_timeout_and_background`

### S5 - Grading and report (crit. 20-21) · 3 files · 22 KB · ~6k

**C41** (crit. 20) - `report.py <folder> --grades -` with grades on stdin writes into `results.json` `correct` (`true` and `false` both) and the given `grader_note` for every graded free answer, `correct: false` and `Skipped.` for a skipped free answer, leaves every mcq entry unchanged, and prints `Score: <correct> / <N>` as its first line
Proof: `uv run --script tests/test_quiz_me.py -k test_c41_grades_written`

**C42** (crit. 20) - After the score, `report.py` prints `Gap list (<k> keep):` and one line per `keep` answer in question order as `<id> <source_ref.label> — <prompt>`, and none for a `drop` answer
Proof: `uv run --script tests/test_quiz_me.py -k test_c42_gap_list`

**C43** (crit. 20) - A free answer, not skipped, with no grade makes `report.py` exit 1 with one stderr line naming its id, and so does a grade with an empty `grader_note`; `results.json` is byte-identical after both
Proof: `uv run --script tests/test_quiz_me.py -k test_c43_missing_grade_refused`

**C44** (crit. 20) - `SKILL.md` Step 7 grades every free answer that is not skipped against `answer` and `accept` with the grading rules of `question-rules.md`, one non-empty `grader_note` each, and shows the report as printed
Proof: `uv run --script tests/test_quiz_me.py -k test_c44_grading_step`

**C45** (crit. 21) - With every answer `drop`, `report.py` prints `Gap list: nothing to card (every answer is flagged drop).`, and `SKILL.md` Step 8 stops on that line without asking; with a `keep` answer, Step 8 asks exactly one yes/no AskUserQuestion to run `/anki-cards <slug>`
Proof: `uv run --script tests/test_quiz_me.py -k test_c45_offer_next_step`

### S6 - Skill files, contracts, install, README (crit. 22-25, Unresolved 4, 7) · 6 files · 62 KB · ~15k

**C46** (crit. 22, Unresolved 4) - `skills/quiz-me/SKILL.md` frontmatter holds `name: quiz-me`, `argument-hint: "<url | file | slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license: MIT`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "quiz me", "test me on this" and "check what I remember", and neither `disable-model-invocation: true` nor `user-invocable: false` (Decision "Skill invocation flags")
Proof: `uv run --script tests/test_quiz_me.py -k test_c46_skill_frontmatter`

**C47** (crit. 22) - The `SKILL.md` body is at most 500 lines and `validate_skill.py skills/quiz-me` exits 0
Proof: `uv run --script tests/test_quiz_me.py -k test_c47_validate_skill`

**C48** (crit. 23) - `docs/contracts.md` holds the `meta.json`, `questions.json` and `results.json` examples of `.design/learning-flow.md` as equal JSON, and the `content.md` anchor forms `[mm:ss](https://youtu.be/<id>?t=<seconds>)`, `<!-- p.N -->` and the heading text
Proof: `uv run --script tests/test_quiz_me.py -k test_c48_contracts_file`

**C49** (crit. 23) - `question-rules.md` states 70% mcq / 30% free, one fact per question, plausible distractors, `hint` and `accept` on free questions, `source_ref` on every question, 15 questions by default and 8 under 1,500 words, and the source language unless `--lang`
Proof: `uv run --script tests/test_quiz_me.py -k test_c49_question_rules`

**C50** (crit. 24) - With `HOME` a temporary folder, `install.sh` exits 0 and leaves `~/.claude/skills/<name>` a symlink to `skills/<name>` for every `skills/<name>` holding a `SKILL.md`
Proof: `uv run --script tests/test_quiz_me.py -k test_c50_install_links`

**C51** (crit. 24) - A second `install.sh` exits 0 and changes nothing: same entries, same link targets, same inode and mtime per link
Proof: `uv run --script tests/test_quiz_me.py -k test_c51_install_twice`

**C52** (crit. 24) - `install.sh --uninstall` exits 0, removes every symlink into this repository, and keeps a symlink named like a skill that points elsewhere and an unrelated entry
Proof: `uv run --script tests/test_quiz_me.py -k test_c52_uninstall_only_own_links`

**C53** (Unresolved 7) - A real directory at `~/.claude/skills/quiz-me` is left with its content unchanged by `install.sh` and by `--uninstall`, each run naming it on stderr and exiting 0
Proof: `uv run --script tests/test_quiz_me.py -k test_c53_real_directory_untouched`

**C54** (crit. 25) - `README.md`'s flow section holds at most ten lines
Proof: `uv run --script tests/test_quiz_me.py -k test_c54_readme_flow`

**C55** (crit. 25) - `README.md`'s prerequisites name `uv`, `defuddle`, Anki and the AnkiConnect add-on `2055492159`
Proof: `uv run --script tests/test_quiz_me.py -k test_c55_readme_prerequisites`

**C56** (crit. 25) - `README.md` lists `/ingest-source`, `/quiz-me` and `/anki-cards`, each followed by the `argument-hint` of its `SKILL.md`
Proof: `uv run --script tests/test_quiz_me.py -k test_c56_readme_commands`

## Swept

- validation: C5, C14 (the `questions.json` gate), C34 (POST body), C17 (missing or broken input), C13 (bad section id)
- failure modes: C35 (timeout), C27 (abandon with `FINISH NOW`), C29 (server gone), C43 (grade missing), C9 (no study folder)
- idempotency and retry: C36 (`--resume` regenerates nothing), C37 (answers survive a restart), C51 (`install.sh` twice), C8 (re-quiz overwrites, `cards.json` untouched)
- authorization: C30 - loopback bind; a single local user, nothing else applies
- concurrency and ordering: C38 (two slugs), C39 (same slug twice, first valid POST wins); question order C21, C28
- data lifecycle: C8 - `questions.json`, `quiz.html`, `results.json` overwritten per run, `cards.json` never written; `localStorage` kept per slug and keyed to `generated_at` (existing); nothing deleted
- external-dependency failure: n/a - no network call; a browser that does not open still leaves the URL printed (C30, C31)
- state transitions: question open C18, C19 · answered C20 · skipped C20, C27 · results view C21, C27 · posted with `correct: null` for free C28 · graded to `true|false` C41
- observability: C30 (URL on stdout), C41, C42, C45 (report), C35 (resume hint), C9, C13, C17, C43 (one stderr line)

## Coverage

Written although the profile is `light`, because the sets are named in the source and cost one line each.

| Set (size) | Member -> proof | Unproven |
| --- | --- | --- |
| `n` rule edges (4) | 1,499 words → 8 C2 · 1,500 → 15 C1 · `--n 20` short C2 · `--n 20` long C2 | - |
| mcq/free mix (3) | 15 → 10/5 C1 · 8 → 6/2 C2 · 20 → 14/6 C2 | - |
| scope thresholds (4 edges) | `words` 6,000 C11 · 6,001 C10 · `duration_s` 1,800 C11 · 1,801 C10 | - |
| `source_type` for `source_ref` (4) | youtube C4, C5 · web C4, C5 · pdf C4, C5 · markdown C4, C5 | - |
| crit. 3 contract breaks (16) | all 16 parametrised in C5 | - |
| section boundaries (7) | `s1` anchor · inside `s1` · `s3` anchor · inside `s3` accepted; `s2` anchor · inside `s2` · inside `s4` rejected - all in C14 | - |
| answer band (4) | `Correct!` · `Incorrect` · `Skipped` (mcq and free) · `Pending review` - all in C20 | - |
| crit. 10 question-view controls (10) | counter · prompt · 4 options · `I GUESSED` · `SUBMIT` · `SKIP →` · `← PREVIOUS` · `NEXT QUESTION →` C18 · text input · `SHOW HINT` C19 | - |
| crit. 11 recorded events (6) | option · typing · submit · skip · hint · guessed - all in C22 | - |
| crit. 12 default flag (6) | wrong · skipped · guessed · hint used · free ungraded → keep; right and plain → drop - all in C24 | - |
| crit. 14 answer keys (8) | `id` · `user_answer` · `skipped` · `guessed` · `hint_used` · `correct` · `grader_note` · `flag` - all in C28 | - |
| invalid POST bodies (7) | all 7 in C34 | - |
| `install.sh` destination states (4) | absent → linked C50 · own link → unchanged C51 · foreign link → kept by uninstall C52 · real directory → untouched C53 | - |
| scripts in the Surface table (5) | `preflight.py` C1, C2, C6, C7, C9-C11, C13, C36 · `build_quiz.py` C4, C5, C14, C15, C17 · `serve_and_wait.py` C30-C35, C39, C57 · `report.py` C41-C43, C45 · `install.sh` C50-C53 | - |
| Unresolved defaults (9) | 1 C24 · 2 C34 · 3 C9 · 4 C46 · 5 C13 · 6 C39 · 7 C53 · 8 C29 · 9 C17 | - |

- Claims naming an exit code, a route or a response shape: C1, C2, C4, C5, C9-C11, C13, C14, C17, C28-C36, C39, C41-C43, C50-C53 - every proof runs the script as a subprocess or drives the page against the real server
- No other check claims more than the single case its proof exercises

## Handoff

One batch. S1-S6 read about 132 KB (~34k tokens) across the seven `quiz-me` files, the second `serve_and_wait.py`, `docs/contracts.md`, the design, `install.sh` and the README, far under the 150k budget, and S1-S5 read the same four scripts, so there is no surface boundary worth a handoff.
