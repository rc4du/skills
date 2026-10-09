# Note type

`vocab.py ensure-model` creates this note type when `modelNames` does not list it, with `createModel` and exactly this payload. A type that exists is never modified: renaming a type or a field after cards exist is a manual operation inside Anki, so the names below are final. Later changes to the templates or the CSS are made inside Anki, not here.

The payload is the `MODEL` literal of `scripts/vocab.py`; this file is printed by `vocab.py model`. After editing the script, regenerate the block below so both stay identical.

The CSS starts from the `.card` rule of `Learn Basic`. One template, `Card 1`: the front shows the image, the word and the word audio; the back adds the part of speech, the definition, the translation, the form note, the sentence and the sentence audio. The image and the form note sit inside conditional sections and the two audio fields are bare replacements, so an empty field leaves nothing on the card.

## `createModel` payload

```json
{
  "modelName": "Learn Vocab",
  "inOrderFields": [
    "Key",
    "Word",
    "WordAudio",
    "Image",
    "PartOfSpeech",
    "Definition",
    "Translation",
    "Sentence",
    "SentenceAudio",
    "FormNote"
  ],
  "css": ".card {\n  font-family: arial;\n  font-size: 20px;\n  text-align: center;\n  color: black;\n  background-color: white;\n}\n\n.image img {\n  max-width: 100%;\n  max-height: 320px;\n}\n\n.word {\n  font-size: 32px;\n  font-weight: bold;\n  margin: 12px 0;\n}\n\n.pos {\n  font-size: 16px;\n  font-style: italic;\n  color: #666;\n}\n\n.translation {\n  color: #666;\n}\n\n.form-note {\n  font-size: 14px;\n  color: #666;\n}\n\n.sentence {\n  margin-top: 16px;\n}\n",
  "cardTemplates": [
    {
      "Name": "Card 1",
      "Front": "{{#Image}}<div class=\"image\">{{Image}}</div>{{/Image}}\n\n<div class=\"word\">{{Word}}</div>\n\n{{WordAudio}}",
      "Back": "{{FrontSide}}\n\n<hr id=answer>\n\n<div class=\"pos\">{{PartOfSpeech}}</div>\n<div class=\"definition\">{{Definition}}</div>\n<div class=\"translation\">{{Translation}}</div>\n{{#FormNote}}<div class=\"form-note\">{{FormNote}}</div>{{/FormNote}}\n\n<div class=\"sentence\">{{Sentence}}</div>\n\n{{SentenceAudio}}"
    }
  ]
}
```

## Fields

| Field | Holds | Written by |
| --- | --- | --- |
| `Key` | `<Word> · <Definition>`; the first field, what Anki's duplicate check compares, so two senses of one word are two notes | script |
| `Word` | the headword in dictionary form, or the whole expression | entry `word` |
| `WordAudio` | `[sound:<file>]`, the headword spoken | script, ElevenLabs |
| `Image` | `<img src="<file>">`, the scene of the sentence | script, from `image_url` |
| `PartOfSpeech` | `noun`, `verb`, `adjective`, ... | entry `part_of_speech` |
| `Definition` | one line of plain English | entry `definition` |
| `Translation` | the PT-BR equivalent | entry `translation` |
| `Sentence` | the sentence with the form found in `<b>` | entry `sentence` and `found` |
| `SentenceAudio` | `[sound:<file>]`, the sentence spoken | script, ElevenLabs |
| `FormNote` | `dwelt: past tense of dwell`; empty when the form found is the headword | entry `form_note` |

Media reaches Anki through `storeMediaFile` and the field holds the file name it returned. Files are named `vocab-<word>-<8 hex digits of the Key>-word.mp3`, `-sentence.mp3` and `-image.<extension of the content type received>`.

## Tags

| Tag | Meaning |
| --- | --- |
| `vocab` | every note this skill writes |
| `vocab::incomplete` | `WordAudio`, `Image` or `SentenceAudio` is empty; set when the note is added, removed by `--repair` |
