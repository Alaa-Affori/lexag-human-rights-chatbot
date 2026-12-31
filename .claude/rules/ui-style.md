---
paths:
  - "app/**"
  - ".streamlit/**"
---

# UI style

The look is calm, simple and professional, like a legal reference.

## Colours
| Name | Hex | Used for |
|---|---|---|
| Ivory | `#FAF7F0` | page background |
| Navy | `#14233C` | sidebar, quote, buttons, links |
| Text | `#1E2430` | body text |
| Sand | `#EFE8D8` | the user's question, hover |
| Line | `#E4DAC4` | thin dividers and borders |
| Gold | `#C5A253` | only the logo, citation squares and focus outlines |

## Fonts
- Source Serif 4 (family name `SourceSerif` in the config) for the logo, the quote and treaty text.
- Inter for everything else.
- Both are stored in `app/static/fonts/`. Do not load fonts from the internet.

## Logo
- Use the files in `app/assets/`; do not redraw them. Light versions go on ivory, dark versions on navy.

## Code
- Prefer Streamlit's own options (`config.toml`, widget settings) over CSS.
- Keep CSS small. Select only with `data-testid` or our own `st-key-...` keys. Never use
  auto-generated classes such as `st-emotion-cache-...`.
- Avoid gradients, heavy shadows, emojis, pill badges, boxes inside boxes and ALL-CAPS labels.
  Animations are short and quiet (about 0.15 s).
- Keep "Legal information, not legal advice." visible on the start page.
- Do not change retrieval, the prompt or the model call as part of a UI task.
