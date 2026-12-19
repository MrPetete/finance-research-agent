# Week 2 Report — Phong

**Week:** December 16–22, 2026
**Role:** Product Lead
**Checkpoint:** December 19

## What I completed

- Added side-by-side Streamlit comparisons. The view shows each figure, date, source link and the rule that triggered the flag.
- Added the prototype risk level and a bar showing the share of comparable groups flagged. The screen indicates when distinct sources are unavailable for comparison.
- Wrote the Solution and Architecture sections for slides 5–10 in [the proposal outline](../docs/proposal-outline.md).
- Verified the comparison and risk display through Streamlit tests with two synthetic sources. The tests also cover transaction grouping with a missing date.

## Blockers and changes from plan

- The application currently routes only JD.com to the real SEC EDGAR collector. JD.com has a cited historical sample, while the two-source comparison is verified with synthetic inputs in tests.
- Live SEC validation needs a valid contact in `SEC_UA`. The independent-source and three-company checks are still open.

**Next week focus:** Record the prototype demo and carry the confirmed behavior into the proposal slides.
