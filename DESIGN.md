# FarsiEval Design Tokens

Locked direction (2026-12-22): a dark Persian-tile laboratory — deep green-black
ink, saffron accent, restrained geometric tile geometry, bilingual RTL/LTR
report. No emoji, no purple-blue gradient, no decorative glass, no cartoon art.

| Token | Value | Use |
|---|---|---|
| `--ink` | `#0e1512` | Page background |
| `--surface` | `#16201b` | Panels |
| `--surface-2` | `#1d2a23` | Raised rows |
| `--line` | `#2c3d34` | Borders |
| `--text` | `#f2ead8` | Primary text |
| `--muted` | `#b9c4ba` | Secondary text |
| `--saffron` | `#e8b34b` | Primary accent |
| `--teal` | `#2fbf9b` | Pass / success |
| `--clay` | `#e0654a` | Fail / danger |
| `--radius` | `14px` | Panels |
| `--space` | `4 / 8 / 16 / 24 / 32 / 48px` | Spacing scale |

Typography: Vazirmatn when available on the reader system, then Tahoma / system
sans for Persian; Latin uses the same stack with tabular numerals in tables.
Persian body text is 16px with line-height 1.9 and letter-spacing 0. Layout uses
CSS logical properties so one stylesheet serves RTL and LTR. Motion is limited
to opacity/transform transitions under 300ms and is disabled with
`prefers-reduced-motion`.
