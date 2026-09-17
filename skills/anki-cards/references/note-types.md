# Note types

`anki.py ensure-models` creates these two note types when `modelNames` does not list them, with `createModel` and exactly these payloads. A type that exists is never modified: renaming a type or a field after cards exist is a manual operation inside Anki, so the names below are final.

The payloads are the `MODELS` literal of `scripts/anki.py`; this file is printed by `anki.py models`. After editing the script, regenerate the block below so both stay identical.

Templates are Anki's stock Basic and Cloze templates plus a `Source` line on the back. The `Source` field carries the `source` string of the card (`<label> — <url>`).

## `createModel` payloads

```json
[
  {
    "modelName": "Learn Basic",
    "inOrderFields": [
      "Front",
      "Back",
      "Source"
    ],
    "css": ".card {\n  font-family: arial;\n  font-size: 20px;\n  text-align: center;\n  color: black;\n  background-color: white;\n}\n\n.source {\n  font-size: 14px;\n  color: #666;\n  margin-top: 16px;\n}\n",
    "cardTemplates": [
      {
        "Name": "Card 1",
        "Front": "{{Front}}",
        "Back": "{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}\n\n<div class=\"source\">{{Source}}</div>"
      }
    ]
  },
  {
    "modelName": "Learn Cloze",
    "inOrderFields": [
      "Text",
      "Extra",
      "Source"
    ],
    "css": ".card {\n  font-family: arial;\n  font-size: 20px;\n  text-align: center;\n  color: black;\n  background-color: white;\n}\n\n.source {\n  font-size: 14px;\n  color: #666;\n  margin-top: 16px;\n}\n\n.cloze {\n  font-weight: bold;\n  color: blue;\n}\n\n.nightMode .cloze {\n  color: lightblue;\n}\n",
    "isCloze": true,
    "cardTemplates": [
      {
        "Name": "Cloze",
        "Front": "{{cloze:Text}}",
        "Back": "{{cloze:Text}}<br>\n{{Extra}}\n\n<div class=\"source\">{{Source}}</div>"
      }
    ]
  }
]
```

## Field mapping from `cards.json`

| Card `type` | `modelName` | `front` → | `back` → | `source` → |
| --- | --- | --- | --- | --- |
| `basic` | `Learn Basic` | `Front` | `Back` | `Source` |
| `cloze` | `Learn Cloze` | `Text` | `Extra` | `Source` |
