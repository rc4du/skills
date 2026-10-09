# Drafting rules

How to write the text of one vocabulary card. The script never rewrites what you send, so every rule here is yours to apply.

## Headword

- `word` is the dictionary form: the singular of a noun, the base form of a verb, the positive of an adjective. `dwelt` → `dwell`, `mice` → `mouse`, `gave up` → `give up`.
- An expression is one headword, whole: `give up`, `a blessing in disguise`. Do not split it into words.
- One note per sense. Two senses of `draft` are two entries with the same `word` and different definitions.

## Form note

- `found` is the form exactly as it stands in the sentence (`dwelt`, `Reluctant`, `gave up`). The script puts the bold around it.
- When `found` is an inflected form, write `form_note` as `<form>: <what it is> of <headword>`: `dwelt: past tense of dwell`, `mice: plural of mouse`.
- When `found` equals the headword, send no `form_note`; the script empties it anyway.
- When an expression is split in the sentence (`He gave it up last year`), `found` is the whole span from its first word to its last: `gave it up`.
- When the sentence given does not contain the word or any inflection of it, send `found: null`. The note is written with the sentence unchanged and the summary line says so.

## Definition and translation

- `definition` is one line of plain English, for the sense in hand only: no semicolon lists of other senses, no example, no word rarer than the headword. `reluctant` → `unwilling and hesitant to do something`.
- `part_of_speech` is the class of that sense: `noun`, `verb`, `adjective`, `adverb`, `phrasal verb`, `idiom`, `preposition`, `conjunction`.
- `translation` is the PT-BR equivalent of that sense, one or two words when Portuguese has them, otherwise a short phrase: `reluctant` → `relutante`, `dwell on` → `remoer`.

## Sentence

- An entry with a sentence: never rewrite the user's sentence. Send it character for character, typos and punctuation included, with no HTML.
- An entry without a sentence: write one English sentence of 8 to 16 words that contains the headword or one of its inflections, shows the sense through context rather than defining it, and describes a scene that can be drawn. Set `found` to the form you used.
- There is no length limit on a sentence the user gave and no warning for a long one.

## Senses

- A sentence settles the sense: use the one the sentence shows and ask nothing.
- Without a sentence, a word with more than one common sense gets a question. List two to four senses, the most frequent first, each as part of speech plus a one-line definition. Rare, archaic and technical senses stay out unless the user asks.
- A word with one common sense gets no question, even when a dictionary lists rare ones.
- A sense is already carded when a note returned by `lookup` has the same part of speech and a definition that means the same thing, whatever its wording.

## Image prompt

- Describe the scene of the sentence in one or two plain sentences: who, doing what, where. Draw the moment the headword names, not the word itself.
- For an abstract word, pick the concrete situation the sentence gives it.
- End the prompt with the style suffix, unchanged: `Flat illustration, solid colours, simple background, no text in the image.`
- No letters, captions or speech bubbles: the image sits on the front of the card beside the word, and text in it would give the answer away or mislead.
