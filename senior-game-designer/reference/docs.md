# Doc shapes and build lists

Keep docs short and scannable: tables over prose, one page per feature where possible. Everything lives in
`assets/<slug>/design.md` (split into more files only when it gets long).

## One-pager (concept)
Title + one-line pitch | Fantasy | 3 pillars | Genre + 2 reference games (what we take from each) | Platform,
audience, session | Core / session / meta loop | Key mechanics (3-5) | What makes it different | Scope + biggest
risk | First prototype: what it must prove.

## Feature spec
1. Goal - player-facing, one line; pillar it serves.
2. Behaviour - plain words, then rules.
3. States - table: state | enters when | exits when | can do.
4. Inputs + timings - table with units.
5. Feedback - per state: visual / animation / sound / camera / UI.
6. Edge cases.
7. Tuning table - name | default | unit | range | intent.
8. Build lists (below). 9. Out of scope. 10. Open questions.

## Enemy sheet
Name, role, one rule, stats (HP, damage, speed, sight range), moveset table (move | telegraph s | active s |
recovery s | damage | counter), behaviour states, weakness, reward, clips + sounds.

## Level beat chart
| # | Beat | Purpose (teach/test/rest/twist/climax) | Mechanics | Enemies | Intensity 1-5 | Length |

## Playtest plan
Build + date | Questions this test answers | Tasks to give the tester | What to watch | Metrics (2-3) |
What result changes what | Results + decisions (filled after).

## Build lists (the handoff - same slug, shared names)
**Assets -> senior-modeler** (or Tripo/Meshy via senior-producer for background/prototype items)
| Asset | Type (prop/env/character/weapon/vehicle) | Real size | Style notes | Animated? Face? | Priority |

**Clips + events -> senior-animator**
| Clip | Loop | Length / timing (from spec) | Events (name @ phase) | Root motion / in place |

**Visual cues -> senior-vfx-artist**
| Effect | Player signal | Event and timing | Footprint or anchor | Art, scale and camera |
|---|---|---|---|---|

**Sounds -> senior-sound-designer**
| Name (SFX_...) | Trigger (event / UI state) | Feel | Length | Variations |

**Spec -> senior-gameplay-engineer**
The feature spec itself: rules, states, edge cases and the tuning table (every value designer-tunable).

Event names are the contract between clips, VFX, sounds and code - pick them once (`Hit`, `Footstep_L`, `Cast_Release`)
and use them everywhere.
