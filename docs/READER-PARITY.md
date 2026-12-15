# V1.0 reader parity acceptance (V7.0 prototype)
Source: 听读圣经-V7.0-朗读恢复修复.html (internal title V6.9). Source excerpts archived separately; full byte-identical HTML not yet archived.

All items pending implementation verification and browser acceptance.

| ID | Requirement | Batch |
|---|---|---|
| R01 | Top aligned verses | 3C |
| R02 | Default 32px | 3C |
| R03 | 22–42px in 2px increments | 3C |
| R04 | Measured pagination without shrinking text; handle oversized sentence | 3B |
| R05 | Horizontal sequential pages before cards | 3B |
| R06 | Vertical random segment starts within selected topic | 3B |
| R07 | Real preselected underlying card | 3B |
| R08 | Ignore diagonal gestures; horizontal 65px/1.65, vertical 85px/1.85 | 3B |
| R09 | Return to prior card and sentence for 5500ms | 3B |
| R10 | Silent by default, no silent button | 3C |
| R11 | Exclusive single/continuous | 3C |
| R12 | Sentence splitting and highlight | 3D |
| R13 | Tap active sentence to pause/resume | 3D |
| R14 | Three-zone playing header | 3C |
| R15 | Brand always visible | 3C |
| R16 | Single stops at card end | 3D |
| R17 | Continuous advances sequentially | 3D |
| R18 | 120ms cancel-to-speak delay, test Safari | 3D |
| R19 | Token guards stale callbacks | 3D |
| R20 | Book/chapter/verse lookup | 3C |
| R21 | Compound verse ranges | 3C |
| R22 | Highlight located sentence | 3C |
| R23 | Stable scripture address and sentence position | 3C |
| R24 | Count actual foreground speech | 3D |
| R25 | Split intervals at local midnight | 3D |
| R26 | Seven-day history | 3D |
| R27 | History nested in settings | 3C |
| R28 | First-use guide and replay | 3C |
| R29 | Arrow keys and Escape | 3C |
| R30 | Reduced motion | 3B |

Do not copy prototype defects: oversized single sentence can clip; page navigation during speech must cancel/restart safely; visibility changes stop speech in original, not automatic resume; canceled/interrupted events need explicit state handling. Preserve new brand, daily reading and topic selection. No data changes. 3E verifies all items; production build remains pending.
