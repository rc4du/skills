---
name: anki-english-vocab
description: Turns English words and expressions into Anki recognition cards with an image, word audio and sentence audio. Takes one or more entries as free text, each with or without the sentence it was found in, drafts the headword, part of speech, plain-English definition, PT-BR translation and example sentence, asks only when a word is ambiguous or already carded, generates the image through the Higgsfield MCP and the audio through ElevenLabs, and writes one Learn Vocab note per sense through AnkiConnect. Use when the user says "add this word to Anki", "make a vocab card", "card this word", "vocabulary card for", "I found this word while reading", pastes English words or expressions to learn, runs /anki-english-vocab, or asks to repair incomplete vocabulary cards with --repair. Do NOT use for cards made from a quiz or a study folder (anki-cards skill), for quizzing (quiz-me skill), for fetching a source (ingest-source skill), for translating a text, or for editing or deleting notes already in Anki.
argument-hint: "<word or expression>[: <sentence>] ... [--deck <name>] | --repair"
allowed-tools: "Bash(${CLAUDE_SKILL_DIR}/scripts/* *), mcp__higgsfield__generate_image, mcp__higgsfield__jobs_wait"
license: MIT
metadata:
  author: Carlos Eduardo Ribeiro
  version: 1.0.0
---

# anki-english-vocab

Turn English words the user met while reading into Anki notes of type `Learn Vocab`, one recognition card per sense: image, word and word audio on the front; part of speech, English definition, PT-BR translation, the sentence with the word in bold and the sentence audio on the back. Anki is the only state: nothing is written to disk, and a card whose image or audio failed is tagged `vocab::incomplete` until `--repair` completes it.

You draft the text of each card and call the image tool. Everything that touches Anki or ElevenLabs goes through `scripts/vocab.py`, so run it instead of reproducing its work. It needs `shared/ankiconnect.py` of the repository this skill is symlinked from.

## Arguments

`$ARGUMENTS` is free text: `<word or expression>[: <sentence>] ... [--deck <name>]`, or `--repair` alone.

| Argument | Meaning | Default |
| --- | --- | --- |
| entries | one or more entries, each a word or an expression, each with or without the sentence it was found in | required unless `--repair` |
| `--deck <name>` | deck for the new notes | `ANKI_VOCAB_DECK`, then `English::Vocabulary` |
| `--repair` | fill the empty media fields of the notes tagged `vocab::incomplete`; adds nothing | off |

You separate the entries yourself. Commas, semicolons and new lines separate entries; a sentence follows its word after a colon, a dash or inside quotes. `reluctant: She was reluctant to leave.`, `dwelt "She dwelt on it for days"` and `give up, a blessing in disguise` are all valid calls.

## Workflow

### Step 1: Parse the call

- `--repair`: go to the Repair section.
- no entry and no `--repair`: print the usage line and stop.

```
usage: /anki-english-vocab <word or expression>[: <sentence>] ... [--deck <name>] | --repair
```

Otherwise list the entries. For each one, the headword is its dictionary form (`dwelt` → `dwell`, `gave up` → `give up`); keep the sentence exactly as typed.

### Step 2: Check Anki before anything is spent

Run the three commands in this order, each only when the previous one exited 0. Pass every headword to `lookup` in one call.

```bash
${CLAUDE_SKILL_DIR}/scripts/vocab.py ensure-running
${CLAUDE_SKILL_DIR}/scripts/vocab.py ensure-model
${CLAUDE_SKILL_DIR}/scripts/vocab.py lookup <headword> ["<expression>" ...]
```

- `ensure-running` exit 1: print its stdout as is (the add-on code `2055492159`, the install steps and the line telling the user to run `/anki-english-vocab` again) and stop. Nothing is generated or written.
- `ensure-model` creates the note type `Learn Vocab` when it is missing (payload in `references/note-types.md`) and never modifies one that exists.
- `lookup` prints a JSON list of the `Learn Vocab` notes, in any deck, whose `Word` equals one of the headwords ignoring case: `note_id`, `word`, `part_of_speech`, `definition`, `deck`. No match prints `[]`.
- Any other exit 1 (an unknown `VOCAB_TTS_PROVIDER`, an AnkiConnect error): print the stderr line and stop.

These three finish before the first image and the first audio request, so a closed Anki or a duplicate costs nothing.

### Step 3: Draft, and ask once if needed

Read `${CLAUDE_SKILL_DIR}/references/drafting-rules.md` now; it holds the rules for the headword, the form note, the definition, the translation, the sentences and the senses.

Decide the sense of every entry, collecting questions instead of asking them one by one:

- An entry with a sentence gets no sense question: the sense is the one the sentence uses.
- An entry without a sentence whose word has more than one common sense gets a question listing two to four senses, each as part of speech plus a one-line definition. The user picks one or more, and every sense picked becomes its own note.
- When `lookup` returns notes for a headword and the entry has no sentence, show the senses already carded and ask whether to add a new one. A sense the user names becomes an entry to write; if the user declines, the entry is skipped the same way as below, with the `part_of_speech` and `definition` of the first note found.
- When `lookup` returns notes for a headword and the entry's sentence uses a sense already carded, the entry is skipped: pass it to `add` with `"skip": true` and the `part_of_speech` and `definition` of the note found, and generate no image for it.

Then:

- One question or more: stop exactly once, with one message carrying every question of the call, before anything is generated for any entry. Continue with Step 4 when the user answers.
- No question: print the understood list (one line per entry: headword, part of speech, then `your sentence` or `generated sentence`) and go on without a stop.

```
reluctant (adjective) - your sentence
dwell (verb) - generated sentence
```

### Step 4: Generate the images

Call `mcp__higgsfield__generate_image` once per entry to write (never for a skipped one), with `model: "gpt_image_2_5"`, `aspect_ratio: "4:3"` and a `prompt` made of the scene of the entry's sentence, described in one or two plain sentences, followed by the style suffix, unchanged:

```
Flat illustration, solid colours, simple background, no text in the image.
```

Each call answers at once with a job, not with the image: `results[0].id` and `status: "pending"`. After the last call, wait for all of them together with `mcp__higgsfield__jobs_wait` (`jobs: [{"index": 0, "job_id": "<id>"}, ...]`, at most 15 s per call), and call it again while `all_terminal` is `false`. The `result_url` of a `completed` job is that entry's `image_url`.

When a call fails or is refused, or its job ends without a `result_url`, do not generate it again: the entry gets `"image_url": null` and `image_error` with the reason in a few words, the note is still written, and `--repair` fills the image later.

### Step 5: Write the notes

Send every entry of the call, in the order the user gave them, as JSON on stdin:

```bash
${CLAUDE_SKILL_DIR}/scripts/vocab.py add [--deck <name>] <<'JSON'
{"entries": [
  {"word": "dwell", "part_of_speech": "verb", "definition": "to keep thinking or talking about something", "translation": "remoer", "sentence": "She dwelt on it for days", "found": "dwelt", "form_note": "dwelt: past tense of dwell", "image_url": "https://..."},
  {"skip": true, "word": "reluctant", "part_of_speech": "adjective", "definition": "unwilling and hesitant to do something"}
]}
JSON
```

| Key | Holds |
| --- | --- |
| `word` | the headword in dictionary form, or the whole expression |
| `part_of_speech` | `noun`, `verb`, `adjective`, `adverb`, `phrasal verb`, `idiom`, ... |
| `definition` | one line of plain English |
| `translation` | the PT-BR equivalent |
| `sentence` | the user's sentence exactly as typed, or the one you wrote; no HTML |
| `found` | the form as it stands in the sentence (`dwelt`), or `null` when the sentence does not contain the word |
| `form_note` | `<form>: <what it is> of <headword>` when `found` differs from the headword, otherwise omit |
| `image_url` | the URL from Step 4, or `null` |
| `image_error` | why there is no image, when `image_url` is `null` |
| `skip` | `true` for a sense already carded; then only `word`, `part_of_speech` and `definition` are read |

The script puts the bold around `found`, builds `Key` as `<Word> · <Definition>`, requests the word audio and the sentence audio from ElevenLabs, downloads the image, stores the three files with `storeMediaFile`, adds one note per entry tagged `vocab`, and calls `sync` once. It prints one line per entry starting with `added`, `incomplete`, `skipped` or `failed`, then `added X · incomplete Y · skipped Z (already in Anki) · failed W`, then, when any note in Anki is still tagged `vocab::incomplete`, `N incomplete cards in Anki; run /anki-english-vocab --repair`.

Show its stdout to the user as printed. An `incomplete` line names each missing medium with its reason (`word audio: HTTP 401`); a line starting with `export` names the variable to set before `--repair`; a `sync failed` line still exits 0. On exit 1, print the stderr line: nothing was added after it.

### Repair (`--repair`)

```bash
${CLAUDE_SKILL_DIR}/scripts/vocab.py ensure-running
${CLAUDE_SKILL_DIR}/scripts/vocab.py pending
```

`pending` reads the notes tagged `vocab::incomplete` and prints a JSON list: `note_id`, `word`, `definition`, `sentence` (no HTML) and `missing`, drawn from `word_audio`, `sentence_audio`, `image`. When it prints `nothing to repair`, show that line and stop without calling `mcp__higgsfield__generate_image`.

For every note whose `missing` holds `image`, generate the image with the same call as Step 4, its scene taken from the `sentence` that `pending` printed, and wait for the jobs the same way. Then:

```bash
${CLAUDE_SKILL_DIR}/scripts/vocab.py repair <<'JSON'
{"images": [
  {"note_id": 1759800000001, "url": "https://..."},
  {"note_id": 1759800000002, "error": "generation refused"}
]}
JSON
```

Leave `images` empty when no note misses its image. The script generates the missing audio from each note's own `Word` and `Sentence`, writes only the fields that were empty, removes `vocab::incomplete` from every note whose three media fields are now filled (including one completed by hand in Anki), and ends with `repaired X · still incomplete Y`. Show its stdout as printed.

## Examples

### Example 1: one word with its sentence

User says: `/anki-english-vocab reluctant: She was reluctant to leave.`
Actions:

1. Headword `reluctant`, sentence kept as typed.
2. `ensure-running`, `ensure-model`, `lookup reluctant` → `[]`.
3. No question. Print `reluctant (adjective) - your sentence`.
4. One `mcp__higgsfield__generate_image` call: a woman pausing at an open front door with her coat on, looking back into the room, plus the style suffix. `mcp__higgsfield__jobs_wait` returns the `result_url`.
5. `add` with one entry, `found: "reluctant"`, no `form_note`.

Result: `added reluctant (adjective)` and `added 1 · incomplete 0 · skipped 0 (already in Anki) · failed 0`.

### Example 2: several entries, one ambiguous, one already carded

User says: `/anki-english-vocab draft, dwelt "She dwelt on it for days", give up: Never give up on a friend.`
Actions:

1. Headwords `draft`, `dwell`, `give up`.
2. `lookup draft dwell "give up"` → one note: `give up` (phrasal verb) - to stop trying.
3. `draft` has no sentence and several common senses; `give up` in the sentence is the sense already carded. One stop: "Which senses of *draft*? 1. noun - a first version of a text. 2. noun - a current of cool air in a room. 3. verb - to write a first version." The user picks 1 and 3.
4. Three images: `draft` (noun), `draft` (verb), `dwell`.
5. `add` with four entries: two for `draft`, `dwell` with `found: "dwelt"` and `form_note: "dwelt: past tense of dwell"`, and `give up` with `"skip": true`.

Result: `added 3 · incomplete 0 · skipped 1 (already in Anki) · failed 0`.

### Example 3: audio failed, then repair

User says: `/anki-english-vocab thrive`, with `ELEVENLABS_API_KEY` not exported.
Actions: Steps 1-5 run; `add` prints `incomplete thrive (verb) - word audio: ELEVENLABS_API_KEY unset; sentence audio: ELEVENLABS_API_KEY unset`, then `export ELEVENLABS_API_KEY, then run /anki-english-vocab --repair`, the total line and `1 incomplete cards in Anki; run /anki-english-vocab --repair`.
The user exports the key and says `/anki-english-vocab --repair`: `pending` lists `thrive` with `missing: ["word_audio", "sentence_audio"]`, no image is generated, `repair` runs with `{"images": []}`.
Result: `repaired thrive` and `repaired 1 · still incomplete 0`.

## Troubleshooting

### `VOCAB_TTS_PROVIDER=<value> is not supported; available: elevenlabs`

Cause: the variable names a provider that has no adapter.
Solution: unset it or set it to `elevenlabs`. Nothing was generated or written.

### `incomplete ... word audio: HTTP 401`

Cause: ElevenLabs refused the key.
Solution: export a valid `ELEVENLABS_API_KEY` in the shell that runs Claude Code, then `/anki-english-vocab --repair`. The note is already in Anki without audio.

### `incomplete ... word audio: HTTP 402`

Cause: the plan does not cover the voice. A free ElevenLabs plan cannot use a Voice Library voice through the API.
Solution: set `ELEVENLABS_VOICE_ID` to one of the account's default voices, or upgrade the plan, then `/anki-english-vocab --repair`.

### `incomplete ... image: <reason>`

Cause: the image call failed, was refused or ran out of credits (the reason is the `image_error` you passed, or `no result URL` when there was none), or the download of its URL failed.
Solution: `/anki-english-vocab --repair` generates it again from the note's sentence.

### `failed ... addNote: cannot create note because it is a duplicate`

Cause: a `Learn Vocab` note with the same `Key` (`<Word> · <Definition>`) already exists; the sense was carded with the very same definition.
Solution: nothing to do. The media stored for it stays unused in `collection.media` until Anki's Check Media removes it.

### `AnkiConnect unreachable at ...`

Cause: Anki was closed after Step 2.
Solution: run `/anki-english-vocab` again with the same entries.

### `ModuleNotFoundError: No module named 'ankiconnect'`

Cause: the skill folder was copied instead of symlinked, so `shared/` is not beside `skills/`.
Solution: run `./install.sh` from the repository.
