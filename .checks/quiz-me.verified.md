# quiz-me Verification

**Verdict**: PASS
**Profile**: light (no `## tlc-implement` section in `CLAUDE.md`, no `AGENTS.md`; the user kept `light` after round 1, checklist Sources `.checks/quiz-me.md:9`)
**Diff range**: 4917df3..HEAD (871e786). Round-2 fix `b28b9f0..871e786`: `94781b4` amends criterion 18 in `.tasks/quiz-me.md` and rewords C3, C12, C16, C23, C33, C37, C38, C41 and C46, adds C57; `871e786` adds the proofs for them in `tests/test_quiz_me.py` (+49/-9)
**Round**: 2 - scoped
**Verifier**: independent sub-agent (author != verifier); did not write the code and did not run round 1

All 57 checks are proven at `871e786`. The whole proof runner ran once at HEAD with 75 items passed and 0 failed. Each of `test_c01`-`test_c57` shows up in the output as PASSED, and each is defined once (`rg -c '^def test_c\d\d_'` = 57, no duplicates). Each check has an assertion at a located `file:line` that tests the value the checklist defines.

Every changed or new check was compared against the binding sources, including C37 against amended criterion 18, and none contradicts them. Round-1 gaps 1-11 are closed. Gap 12, the `ui`-only enumeration, stays open but does not gate under `light`. This round found two residual precision notes and one copy note. None of them gates.

## Scope of this round

- **Re-examined at `871e786`:**
  - the three files the fix touched: `.tasks/quiz-me.md`, `.checks/quiz-me.md` and `tests/test_quiz_me.py`
  - the ten checks it changed or added, compared against the task and the design
  - amended criterion 18
  - the twelve round-1 gaps
  - every citation into `tests/test_quiz_me.py`, because line numbers after `:578` moved
- **Carried from `0fb7640`:** everything the fix could not reach. `git diff --stat 0fb7640..HEAD` lists only `.checks/quiz-me.md`, `.checks/quiz-me.verified.md`, `.tasks/quiz-me.md` and `tests/test_quiz_me.py`. Nothing under `skills/`, `docs/`, `.design/`, `install.sh` or `README.md` changed, so their round-1 readings stand. Citations into `SKILL.md` below were re-read at HEAD anyway.
- **Proofs:** re-run in full at `871e786` (Gate).

## Steps that did not run under `light` (carried from 0fb7640, restated)

- **Step 1, the per-screen enumeration (`ui`).** The narrow contradiction comparison ran for every changed check (table below). The enumeration did not run as a gate. What round 1 noted in passing is carried into Gaps #1 as not gating. The fix did not touch the interface: `quiz-template.html` is unchanged since before the range.
- **Step 3, the `Coverage` recompute and the `Test policy` verdicts (`standard`, `ui`).** Not run. The checklist has a voluntary `Coverage` table, and the fix only added C57 to its "scripts" row. There is no `## Test policy` section.
- **Step 4, fault injection (`standard`, `ui`).** Not required. A voluntary set of four ran on the assertion surfaces the fix created (Faults injected).

## Binding sources

| Source | Opened | Contradiction | Uncovered |
|---|---|---|---|
| `.tasks/quiz-me.md` (verified at 871e786) | yes, read in full at HEAD | **None.** Criterion 18 (`:45`) is amended and dated 2026-09-23 by Carlos. `localStorage` belongs to the origin, so answers come back when the new server binds the old port. Criterion 15's first free port ≥ 8000 gives that port whenever the ports below it are as they were. On another port the quiz starts empty, and that is accepted. C37 (`crit. 18 as amended`) proves exactly the same-origin case, and its `second.base == first.base` (`test_quiz_me.py:1068`) asserts that the rebind lands on the old origin. The checklist's Out of scope (`.checks/quiz-me.md:17`) and Sources (`:9`) record the acceptance. The conversation itself is not something I can open: the amendment text in the task and the brief are the record. The other changed checks match their criteria. C12 matches criterion 6, "`scope` becomes `"all"` or the list of chosen ids". C16 matches criterion 9 and Observable "no request is made before submit". C23 matches criterion 12's `<pct>% · <k> skipped`, which does not decide whether free skips count. The checklist now counts every skipped question, which reads the same as the reference's `29% · 12 skipped` and contradicts nothing. C33 matches criterion 16, "writes the body". C38 matches criterion 19. C41 matches criterion 20, `true\|false`. C57 matches criterion 15's command, criterion 17's 7,200 s and the Decided checkpoint row's "run as a background task" | Round-1 gaps 2 and 6 now have checks (C57, C12). Residual: nothing asserts a lower bound on the server's wait (Gaps #3) |
| `.design/learning-flow.md` (verified at 871e786 for the changed checks) | yes, read in full at HEAD | **None.** C46 now carries Decision "Skill invocation flags" (`:265`, "all three model-invocable and user-invocable") as "neither `disable-model-invocation: true` nor `user-invocable: false`". C57 matches Decision "Feedback loop" (`:247`: background task, 7200 s → exit 2). The Abandoned-quiz state and decision (`:45`, `:254`) do not decide anything about the port, so amended criterion 18 does not contradict them | Round-1 gap 7 now has a check (C46) |
| `.design/learning-flow.md` → Reference UI (C16 and C23 re-compared at 871e786; enumeration carried from 0fb7640) | yes, `:100-108` | **None.** C23's new `17% · 7 skipped` has the drawn shape `29% · 12 skipped`. C16 adds no copy | Carried, not gating (`ui` only): Gaps #1 |
| `docs/contracts.md` (carried from 0fb7640) | yes, re-read at HEAD for C33 and C41 | **None.** Nothing in it decides `results.json` bytes, so C33's "equal as JSON" is open to it. C41's `true` and `false` match `:138`, "after grading every entry holds `true\|false`". This round's brief names it as the file criterion 23 names, not as a binding source, which agrees with the checklist (`.checks/quiz-me.md:8`) | - |

## Checks

Proofs verified at `871e786`. Each row ran in the single invocation in Gate, and "PASSED" is pytest's own per-item line. C4 ran as 4 items and C5 as 16. Line numbers point into `tests/test_quiz_me.py` unless another file is named. All of them were refreshed at `871e786`: lines up to `:578` did not move, and those after moved by +2 to +31.

The **R2** column says what this round did with the row:
- **re-checked**: the claim or its proof changed in the fix, so the claim was compared against the binding sources and the assertion re-read.
- **carried**: the claim and its assertions are unchanged from `0fb7640`. Only the line numbers were refreshed.

Shared helpers, unchanged at `:196-399`:
- `ok` `:219-221` asserts `returncode == 0`.
- `refused` `:224-230` asserts the exit code, an empty stdout and exactly one stderr line.
- `serving` `:234-249` runs the real `serve_and_wait.py` and asserts the `http://127.0.0.1:` URL at `:242`.
- `play_scenario` `:356-376` ends at the `Quiz Results` heading (`:376`).
- The `SCENARIO_*` literals are at `:379-381`.
- `correct_text` `:392-393`.
- `submit_results` `:396-399`.

| Check | Claim | Proof run | Evidence | R2 | Result |
|---|---|---|---|---|---|
| C1 | 1,500 and 9,800 words → 15/10/5, `scope` `"all"`, `slug`, `quiz_lang`, ISO `generated_at` | `test_c01_default_count` PASSED | `:410` `(out["n"], out["mcq"], out["free"]) == (15, 10, 5)`; `:411`-`:414` scope, slug, `quiz_lang == "en"`, `ISO_WITH_OFFSET.match` | carried | PASS |
| C2 | 1,499 → 8/6/2; `--n 20` → 20/14/6 for both | `test_c02_short_count_and_n_flag` PASSED | `:421` `== (8, 6, 2)`; `:422-424` `== (20, 14, 6)` for short and long | carried | PASS |
| C3 | Step 3 writes the `questions.json` header and counts; **Step 1** says use the counts as printed | `test_c03_generation_step` PASSED | `:428-429` Step 1 contains ``"Use `n`, `mcq`, `free` and `generated_at` exactly as printed. Do not recompute the counts."`` (`SKILL.md:54`); `:430-431` Step 3 contains the write sentence (`SKILL.md:70`). The claim now places the sentence where it is | re-checked | PASS |
| C4 | valid 8-question file accepted per source type (4) | `test_c04_valid_questions_accepted[…]` 4 PASSED | `:440`/`:442`/`:444` ref preconditions; `:446` `ok(run(BUILD, …))`; `:447` stdout is the `quiz.html` path | carried | PASS |
| C5 | 16 contract breaks → exit 1, `questions.json invalid:`, no page | `test_c05_contract_breaks_rejected[…]` 16 PASSED | `:457-474` the 16 breaks; `:484` `refused(…)`; `:485` `line.startswith("questions.json invalid:")`; `:486` no `quiz.html` | carried | PASS |
| C6 | `--lang pt` / default `en`; rules language sentence | `test_c06_lang` PASSED | `:491` `== "pt"`; `:492` `== "en"`; `:494` `## Language` sentence | carried | PASS |
| C7 | `exclude` one entry per card; Step 3 excludes those facts | `test_c07_exclusion_list` PASSED | `:511` `out["exclude"] == [{question_id, type, front, back} …]`; `:512` Step 3 sentence | carried | PASS |
| C8 | re-quiz replaces page and results, `cards.json` byte-identical | `test_c08_requiz_overwrites_and_keeps_cards` PASSED | `:528` old page gone; `:534` `read_json(results.json) == body`; `:538` `read_bytes() == cards_bytes`; `:539` Step 3 statement | carried | PASS |
| C9 | missing folder → exit 1, path on stderr, nothing created; Step 1 stops | `test_c09_missing_folder` PASSED | `:545` `refused(…)`; `:546` path `in line`; `:547` `list(home.iterdir()) == []`; `:548` Step 1 text | carried | PASS |
| C10 | 6,001 words and 1,801 s → `ask_scope: true`, outline | `test_c10_long_source_asks` PASSED | `:559` `is True`; `:560` `== "all"`; `:561` `outline == [{"id", "title"} …]` | carried | PASS |
| C11 | 6,000 + 1,800 s and 1,499 → `ask_scope: false` | `test_c11_short_source_does_not_ask` PASSED | `:569` `is False`; `:570` `== "all"` | carried | PASS |
| C12 | Step 2: one question only when `ask_scope`, `<id> <title>`, `all` first recommended, **`all` keeps `"all"`, typed ids take the list `preflight.py --sections` prints**, nothing when false | `test_c12_scope_question_step` PASSED | `:575`-`:578` as round 1; `:579` ``"- `all`: `scope` stays `\"all\"`."`` (`SKILL.md:60`); `:580` ``"`scope` is the list it prints, for example `[\"s1\", \"s3\"]`."`` (`SKILL.md:61`); `:581` ``"When `ask_scope` is `false`, ask nothing."``. The `preflight.py <slug> --sections <ids>` half of `SKILL.md:61` is not in the asserted text (Gaps #4) | re-checked | PASS |
| C13 | `--sections 1,3` / `s1,s3` → scope, ranges, labels; `9` → exit 1 naming `9` | `test_c13_sections_flag` PASSED | `:589` `ask_scope is False`; `:590` `== ["s1", "s3"]`; `:593-594` labels; `:596`, `:598` ranges; `:599` `refused(…)`; `:600` `"'9'" in line` | carried | PASS |
| C14 | labels inside `s1`/`s3` accepted; `s2` anchor, inside `s2`, inside `s4` rejected | `test_c14_labels_inside_sections` PASSED | `:605` minutes `0, 1, 4, 5`; `:607` `ok`; `:609` minutes `2, 3, 7`; `:612` `refused`; `:613` `"outside the chosen sections" in line`; `:614` no page | carried | PASS |
| C15 | no external refs; `quiz-data` equals `questions.json` | `test_c15_single_file_verbatim` PASSED | `:623`-`:625` no `<script src`, `<link href`, `@import`, `url(`; `:628` `embedded.group(1) == questions.json text` | carried | PASS |
| C16 | nothing but `quiz.html` through a whole quiz (options, free input, `SHOW HINT`, `I GUESSED`, SKIP, `RESULTS →`, `FINISH NOW`, results view); SUBMIT sends one POST to `/results` *(browser)* | `test_c16_no_other_request` PASSED | `:637` listener before `goto`; `:639` `play_scenario(page)` (option, free, guessed, skip, hint, `RESULTS →`, results heading, `:356-376`); `:640` `seen == [server.url]`; second page `:643` method+URL listener; `:646` `FINISH NOW`; `:648` `seen == [f"GET {server.url}"]`; `:649` `submit_results`; `:650` exit 0; `:651` `seen == [f"GET {server.url}", f"POST {server.base}/results"]`. Killed M3 at `:640` and M4 at `:648` | re-checked | PASS |
| C17 | missing / non-JSON `questions.json` → exit 1, no page | `test_c17_missing_or_broken_questions` PASSED | `:656` `refused`; `:657` no page; `:659` `refused`; `:660` no page | carried | PASS |
| C18 | open mcq view: counter, heading, 2×2 full-width grid, `I GUESSED` beside `SUBMIT`, five buttons, nothing revealed *(browser)* | `test_c18_mcq_question_view` PASSED | `:668` `QUESTION 1 OF 8`; `:669` heading; `:672`-`:674` rows, columns, equal widths; `:679-680` edges within 1 px of `main`'s content box; `:681-684` sibling; `:685-686` buttons visible; `:688` no `Correct answer`/explanation; `:690` options look alike | carried | PASS |
| C19 | open free view: textbox, `SHOW HINT`, hint only after click, nothing else revealed *(browser)* | `test_c19_free_question_view` PASSED | `:702` textbox; `:703` `SHOW HINT`; `:705-706` hidden before; `:708` hint visible after; `:710-711` still hidden | carried | PASS |
| C20 | five band cases, `Correct answer:` (free with ` OR `), explanation, `I GUESSED` disabled *(browser)* | `test_c20_answer_band` PASSED | `:719-725` cases; `:732` band title; `:734` `f"Correct answer: {correct_text(q)}" in text`; `:735` explanation; `:736` `is_disabled()` | carried | PASS |
| C21 | NEXT/PREVIOUS, PREVIOUS disabled on 1, `RESULTS →` on 8 *(browser)* | `test_c21_navigation` PASSED | `:745` disabled on q1; `:748-749` each next; `:750` no NEXT on q8; `:752-753` PREVIOUS; `:755-756` `RESULTS →` → `Quiz Results` | carried | PASS |
| C22 | storage changes per event; reload restores *(browser)* | `test_c22_local_storage_restore` PASSED | `:765-774` events; `:778` `now != before`; `:781` `QUESTION 3 OF 8`; `:782` typed text; `:783` hint; `:785` `Skipped`; `:786` `aria-pressed == "true"`; `:788` `Correct!`; `:790` chosen option the only marked one | carried | PASS |
| C23 | results copy and rows for the scenario; **`<k> skipped` counts free skips (`17% · 7 skipped` after `FINISH NOW` with only q1 answered)** *(browser)* | `test_c23_results_view` PASSED | `:799-800` `"YOUR SCORE", "4 / 6", "67% · 1 skipped", "2 free answers pending review", "QUESTION BREAKDOWN", "SELECT ALL", "5 of 8 selected"` each `get_by_text(label, exact=True).is_visible()`; `:802` 8 rows; `:805`-`:810` checkbox, `Question i`, badge, `Your answer:`, `Correct answer:`; new: `:813` q1 answered; `:814` `FINISH NOW`; `:815-816` `"1 / 6", "17% · 7 skipped", "0 free answers pending review"` visible. Killed M1 at `:816` | re-checked | PASS |
| C24 | keep defaults (6 cases) *(browser)* | `test_c24_default_flags` PASSED | `:826` `checked == SCENARIO_KEEP` (`:379`) | carried | PASS |
| C25 | selection counter *(browser)* | `test_c25_selection_counter` PASSED | `:836` `4 of 8 selected`; `:839-840` `8 of 8` and all checked; `:842-843` `0 of 8` and none | carried | PASS |
| C26 | results buttons `FINISH NOW` (while unanswered) and `SUBMIT` only *(browser)* | `test_c26_results_actions` PASSED | `:853` `== ["SUBMIT"]`; `:861` `sorted(…) == ["FINISH NOW", "SUBMIT"]` | carried | PASS |
| C27 | `FINISH NOW` from both views: 2-8 `SKIPPED`, POST `skipped: true`, `user_answer: null`, q1 kept *(browser)* | `test_c27_finish_now` PASSED | `:866` both entries; `:881` `SKIPPED` rows 2-8; `:885` q1 `== ("2", False, True)`; `:887` `skipped is True and user_answer is None` | carried | PASS |
| C28 | POST body keys, values, order, flag incl. an unchecked row *(browser)* | `test_c28_post_body` PASSED | `:898` URL `/results`; `:901` `set(body) == {"slug", "submitted_at", "answers"}`; `:903` ISO; `:904` id order; `:908` `set(answer) == ANSWER_KEYS`; `:909-912`; `:914` mcq `correct`; `:916` free `None`; `:917` `grader_note is None`; `:918` flag with q2 unchecked (`:896`, `:905`); `:919` file equals body | carried | PASS |
| C29 | server gone → `Server closed. Run /quiz-me --resume <slug>`, storage kept *(browser)* | `test_c29_server_closed_message` PASSED | `:929-930` terminated; `:932` exact message; `:934` `after == before`; `:935-936` answers in storage | carried | PASS |
| C30 | URL only stdout line, first free port ≥ 8000 skipping a held one, `127.0.0.1` only | `test_c30_bind_and_url` PASSED | `:951` `server.url == f"http://127.0.0.1:{expected}/quiz.html"`; `:954` lsof `addresses == [f"127.0.0.1:{expected}"]`; `:956` no further stdout. Runs `--timeout 3` (`:950`), not the claim's 7200 (Gaps #3) | carried | PASS |
| C31 | opens the URL once in `BROWSER` | `test_c31_opens_browser` PASSED | `:970` `log.read_text("utf-8").splitlines() == [server.url]` | carried | PASS |
| C32 | `200` for the page, `404` for traversal and listing | `test_c32_serves_only_the_folder` PASSED | `:987` `== 200`; `:988-990` `status == 404`; `:991` nothing leaked | carried | PASS |
| C33 | valid POST → `200`, `results.json` **equal as JSON** (re-indented), exit 0 | `test_c33_valid_post` PASSED | `:999` `status == 200`; `:1000` `wait(…) == 0`; `:1001` `read_json(folder / "results.json") == body`; the re-indent is `serve_and_wait.py:196` `json.dumps(data, indent=2, ensure_ascii=False)`. The claim now says what the assertion proves | re-checked | PASS |
| C34 | 7 invalid POSTs → `400` + `error`, no file, still waiting; then `200` | `test_c34_invalid_posts` PASSED | `:1013-1021` the 7 bodies; `:1025` `== 400`; `:1026` non-empty `error`; `:1027` no file; `:1028` `poll() is None`; `:1029` `== 200`; `:1030` exit 0 | carried | PASS |
| C35 | `--timeout 2` → exit 2 within 6 s, no file; Step 6 resume line | `test_c35_timeout` PASSED | `:1037` `== 2`; `:1038` `< 6`; `:1039` no file; `:1040` Step 6 text | carried | PASS |
| C36 | `--resume` → `resume: true`, folder byte-identical; `nothing to resume`; Step 1 jump | `test_c36_resume_regenerates_nothing` PASSED | `:1047` `is True`; `:1048` bytes `== before`; `:1050` `refused`; `:1051` `startswith("nothing to resume")`; `:1052` Step 1 text | carried | PASS |
| C37 | **crit. 18 as amended**: new server on the same origin, reopened page shows question and answers *(browser)* | `test_c37_resume_restores_answers` PASSED | `:1068` `second.base == first.base` (the rebind lands on the old port, the amended criterion's mechanism); `:1070` `QUESTION 3 OF 8` `wait_for()`; `:1071` `input_value() == "partial answer"`; `:1073` `Skipped`; `:1075` `Correct!` | re-checked | PASS |
| C38 | two slugs: different ports, **each page's only key is `quiz:<its slug>`**, each POST its own file *(browser)* | `test_c38_two_slugs_at_once` PASSED | `:1086` `server_a.port != server_b.port`; `:1092` `keys == [f"quiz:{slug}"]`; `:1095` exit 0; `:1099` `results["slug"] == slug`; `:1100` `user_answer == picks[slug]`. The claim no longer carries the half that could not fail | re-checked | PASS |
| C39 | same folder twice: first `200` and exits, second `400`, file unchanged, keeps waiting | `test_c39_same_slug_first_post_wins` PASSED | `:1109` `== 200`; `:1110` exit 0; `:1112` `poll() is None`; `:1114` `== 400`; `:1115` bytes `== written`; `:1117` still running; `:1118` `== first_body` | carried | PASS |
| C40 | the two server copies byte-identical | `test_c40_server_copies_identical` PASSED | `:1128` `filecmp.cmp(SERVE, ANKI_SERVE, shallow=False)` | carried | PASS |
| C41 | grades written, **`true` and `false` both**, skipped free → `false` + `Skipped.`, mcq unchanged, `Score:` first line | `test_c41_grades_written` PASSED | `:1155` `(True, "Matches the accepted 'Finetuning'.")`; `:1156` `(False, "Skipped.")`; `:1157-1158` mcq `== before`; `:1159` `"Score: 5 / 8"`; new: `:1164` `(q3["correct"], q3["grader_note"]) == (False, "Pretraining is not fine-tuning.")`; `:1165` `"Score: 4 / 8"`. Killed M2 at `:1164` | re-checked | PASS |
| C42 | gap list header and lines in order | `test_c42_gap_list` PASSED | `:1173` `lines[1:] == [f"Gap list ({len(keep)} keep):"] + [f"{qid} {labels[qid]} — {prompt}" …]` | carried | PASS |
| C43 | missing grade / blank note → exit 1 naming the id, file byte-identical | `test_c43_missing_grade_refused` PASSED | `:1179` `refused(…, stdin="[]")`; `:1180` `"q3" in line`; `:1181` bytes; `:1182-1185` same for `" "` | carried | PASS |
| C44 | Step 7 grading instructions | `test_c44_grading_step` PASSED | `:1190` Step 7 sentence; `:1191` `"Show that output to the user as printed."`; `:1193` grader-note rule | carried | PASS |
| C45 | all drop → nothing-to-card line, Step 8 stops; keep → one yes/no | `test_c45_offer_next_step` PASSED | `:1199` exact line; `:1201`, `:1202` Step 8 bullets | carried | PASS |
| C46 | frontmatter literals, description, **neither `disable-model-invocation: true` nor `user-invocable: false`** | `test_c46_skill_frontmatter` PASSED | `:1210`-`:1221` as round 1; new `:1222` `data.get("disable-model-invocation", False) is not True`; `:1223` `data.get("user-invocable", True) is not False`. `SKILL.md:1-10` holds neither key (`rg` finds none) | re-checked | PASS |
| C47 | body ≤ 500 lines, validator exits 0 | `test_c47_validate_skill` PASSED | `:1228` `len(body) <= 500`; `:1231` `returncode == 0` | carried | PASS |
| C48 | contracts file examples equal the design's; anchor forms | `test_c48_contracts_file` PASSED | `:1238-1239` `block_with(contracts, key) == block_with(design, key)`; `:1240`-`:1242` anchor forms | carried | PASS |
| C49 | `question-rules.md` statements | `test_c49_question_rules` PASSED | `:1247-1257` each phrase `in text` | carried | PASS |
| C50 | install links every skill | `test_c50_install_links` PASSED | `:1271` names `== repo_skills()`; `:1274` `is_symlink()`; `:1275` target resolves into `skills/<name>` | carried | PASS |
| C51 | second install changes nothing | `test_c51_install_twice` PASSED | `:1284` `link_state(dest) == before` (`:1264-1265`) | carried | PASS |
| C52 | uninstall removes only own links | `test_c52_uninstall_only_own_links` PASSED | `:1296-1298` own links gone; `:1299` foreign link kept; `:1300` unrelated kept | carried | PASS |
| C53 | real directory untouched, named on stderr, exit 0 | `test_c53_real_directory_untouched` PASSED | `:1310` `== 0`; `:1311` path in stderr; `:1312`-`:1313` unchanged | carried | PASS |
| C54 | README flow ≤ 10 lines | `test_c54_readme_flow` PASSED | `:1319` `0 < len(lines) <= 10` | carried | PASS |
| C55 | README prerequisites | `test_c55_readme_prerequisites` PASSED | `:1324-1325` each needed string `in prerequisites` | carried | PASS |
| C56 | README commands with argument hints | `test_c56_readme_commands` PASSED | `:1332` `f"/{name} {data['argument-hint']}" in readme` | carried | PASS |
| C57 | **new**: Step 5 runs the server with `--timeout 7200` and `run_in_background: true` | `test_c57_serve_step_timeout_and_background` PASSED | `:1123` Step 5 contains `"${CLAUDE_SKILL_DIR}/scripts/serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200\n"` (`SKILL.md:90`; the `\n` pins the value, so `72000` would fail); `:1124` ``"Use the Bash tool with `run_in_background: true`."`` (`SKILL.md:93`) | re-checked | PASS |

## Level (carried from 0fb7640)

Every claim that names an exit code, a route or a response shape is proven at the boundary it names. Scripts run as subprocesses (`:203-204`), POSTs go over HTTP to the real server (`:252-262`), and the page runs in system Chrome against it (`:311-317`). C57 is a `SKILL.md` text check and makes no boundary claim. No level gap.

## Landing and Swept rows resolving to existing code (carried from 0fb7640)

No file those rows cite (`quiz-template.html`, `serve_and_wait.py`, `build_quiz.py`) changed since `0fb7640`, so the round-1 table stands. It found `localStorage` keyed per slug and reset on a new `generated_at`, `400` shown as `Rejected: <error>`, the `(mtime_ns, size)` first-valid-POST rule, and the verbatim embed.

## Supplementary run (carried from 0fb7640)

Round 1 ran `tests/test_anki_cards.py -m "not anki"` (70 passed) because the range touched `skills/anki-cards/scripts/serve_and_wait.py`. The round-2 fix does not touch it, and C40 still proves the two copies identical at HEAD.

## Test policy rows

None. The checklist has no `## Test policy` section, and these verdicts are `standard`/`ui` only.

## Faults injected (verified at 871e786, voluntary under `light`)

This set is voluntary. Each fault went into a detached `git worktree` under the scratchpad. After each run, `git checkout -- .` reverted it, and the worktree was removed with `git worktree remove --force` and `prune`. The real tree's `git status --porcelain` was `?? prints/`, `?? transcripts.json` before and after (`diff` empty). Every fault targets an assertion the fix added, which no mutant had made fail before.

| Mutation | Location | Narrowest proof | Killed |
|---|---|---|---|
| skipped count counts mcq only (`q.type === 'mcq' && …skipped`) | `quiz-template.html:388` | `-k test_c23` | yes, at `test_quiz_me.py:816` (`17% · 7 skipped`); the round-1 half would not have caught it (its only skip is an mcq) |
| graded free answer always written `True` | `report.py:90` | `-k test_c41` | yes, at `:1164` |
| `fetch('hint')` on `SHOW HINT` | `quiz-template.html:288` | `-k test_c16` | yes, at `:640` (`…/hint` seen) |
| `fetch('finish')` at the top of `finishNow()` | `quiz-template.html:225` | `-k test_c16` | yes, at `:648` (`GET …/finish` seen) |

No fault went into C12, C46 or C57. They are exact-substring or key assertions on `SKILL.md`, so a change to the text fails them by construction.

## Round-1 gaps: status at 871e786

| # | Round-1 gap | Status | Evidence |
|---|---|---|---|
| 1 | criterion 15 vs 18 conflict settled without the user | **closed** | criterion 18 amended by Carlos (`.tasks/quiz-me.md:45`); checklist Sources `:9` and Out of scope `:17`; C37 relabelled `crit. 18 as amended` |
| 2 | 7,200 s and "run as a background task" unasserted | **closed**, with a residual (Gaps #3) | C57 `:1123-1124` against `SKILL.md:90`, `:93` |
| 3 | C41 `false` never exercised | **closed** | `:1160-1165`; M2 killed |
| 4 | C23 free skips undecided and unprovable | **closed** | claim fixed to "counts skipped free questions too"; `:811-816`; M1 killed |
| 5 | C16 watched only through question 2 | **closed** | `:634-651` whole quiz, `FINISH NOW`, one POST; M3, M4 killed |
| 6 | criterion 6 scope list unchecked on the skill side | **closed**, with a precision note (Gaps #4) | `:579-580` |
| 7 | Decision "Skill invocation flags" unchecked | **closed** | `:1222-1223` |
| 8 | C3 places the sentence in Step 3 | **closed** | claim now says Step 1 (`.checks/quiz-me.md:38`) |
| 9 | C33 "exactly" undefined | **closed** | claim now says "equal as JSON; the server writes it re-indented" (`:134`) |
| 10 | C38 half that could not fail | **closed** | claim reduced to "each page's only key" (`:149`), asserted at `:1092` |
| 11 | `docs/contracts.md` not marked binding | **closed** (no longer applies) | this round's brief names it as the file criterion 23 names, which agrees with the checklist (`:8`); it is an artifact C48 measures against the design |
| 12 | `ui`-only enumeration items | **open, not gating** under `light` | Gaps #1 |

## Gaps still open (ranked)

None gates under `light`.

1. **Round-1 #12, the `ui`-only enumeration (carried from 0fb7640).** These arrangements are drawn but have no check:
   - `SUBMIT`/`SKIP →` under the options
   - the band above `← PREVIOUS`/`NEXT QUESTION →`
   - the boxed score
   - `<k> of <N> selected` to the right of `SELECT ALL`
   - the per-row prompt
   - the checkbox inside its row

   These elements are rendered but not drawn: the `SOURCE` link, the `GUESSED`/`HINT USED` tags, the legend, the status line, `NOT ANSWERED` and `Rejected: <error>`. Under `ui` the arrangement items would FAIL at the weight of a wrong label. The user kept `light`, so they stay notes.
2. **The skill's copy promises the answers without the condition amended criterion 18 accepts.** These places say the answers are kept or restored with no condition:
   - `SKILL.md:93`: "a closed tab loses nothing"
   - `:97`: "your answers are kept in the browser"
   - `:156`: "the page restores the answers from `localStorage`"
   - `:189`: "the answers are still in the page"

   After the amendment, a resume on another port starts empty. No check claims this copy, so it contradicts no check. The user sees it right after a timeout, though, and may want it to say "when the same port is free".
3. **Residual of round-1 #2: nothing bounds the server's wait from below.**
   - C35 asserts only an upper bound: exit 2 within 6 s at `--timeout 2` (`:1038`).
   - C57 proves that `SKILL.md` passes 7200.
   - C30's claim still quotes `--timeout 7200` while its proof runs `--timeout 3` (`:950`).

   A server that capped the wait at, say, 60 s would pass every proof. At HEAD the wait is `done.wait(timeout=config.timeout)` (`serve_and_wait.py:252`), so the behaviour is right but unproven.
4. **C12's typed-ids half is asserted by its tail only.** `:580` matches "`scope` is the list it prints…". The claim's "`preflight.py --sections <ids>`" is at `SKILL.md:61` but is not part of the asserted string, so dropping the re-run instruction would stay green.

## Gate

`uv run --script tests/test_quiz_me.py -v -rA -p no:cacheprovider` at `871e786`: 75 passed, 0 failed in 24.27 s, exit 0. That is 57 checks, with C4 ×4 and C5 ×16 parametrised. Each `test_c01`-`test_c57` appears once as PASSED.
