# Social Media Kit Template (IG / FB / YT)

Copy this template per video (or let the `content-calendar` skill pack it straight into Google Calendar).

## Posting Slot
- **Channel:** `MyChannel`
- **Date / Time:** `YYYY-MM-DD HH:MM TZ`
- **Asset:** `export/<slug>.mp4`
- **Thumbnail / Cover:** `export/<slug>_cover.jpg` *(or `build/hook_strips/<slug>_hook_strip.png` reference)*

---

## Instagram Reels
- **Location tag:** `<City, Country>`
- **Cover frame:** `<1.0s>` *(high contrast, eyes clear, zero cropped landmarks)*
- **Caption:**
  `<Hook sentence>`

  `<2-sentence story & stakes>`

  `<1-second binary or specific topic question>`
- **Hashtags (`3–5` topical + brand):** `#SpecificTopic #Niche #SubNiche #MyChannel`
- **Pinned Comment #1 (post within 60s):** `<Easy-to-answer binary/opinion question>`

## Facebook Reels
- **Location tag:** `<City, Country>`
- **Caption:** `<Tight 2–3 line hook + question>`
- **Hashtags:** `#SpecificTopic #Niche #MyChannel`
- **Pinned Comment #1:** `<Same or slightly adapted debate prompt>`
- *Tip: Turn off empty auto-shared "Photo Story" duplicates.*

## YouTube Shorts
- **Title (`<= 55 chars`, lint with `pipeline/title.py`):** `<Searchable Entity + Hook>`
- **Category:** `Education` | **Language:** `English`
- **Description:** `<2 natural sentences including exact event/person/year/location + 1 question>`
- **Tags (comma-separated search phrases):** `<event year, person name, topic history, niche shorts, MyChannel>`
- **Pinned Comment #1:** `<Binary/pick-one question>`

---

## Optional: Counterbalanced A/B Test Template (`AB / BA`)
To test any hypothesis (e.g., hashtags, cover style, hook angle) **without guessing**, run 4 matched normal-weekday videos:

| Slot | Day | Group A (Control) | Group B (Variant) |
|---|---|---|---|
| Region/Series 1 | Day 1 | Video 1 *(Control)* | — |
| Region/Series 2 | Day 1 | — | Video 2 *(Variant)* |
| Region/Series 1 | Day 2 | — | Video 3 *(Variant)* |
| Region/Series 2 | Day 2 | Video 4 *(Control)* | — |

Measure after **48h settle time**: Reach/Views, YT `AVD%`, FB `3s+` stop-scroll `%`, `YT_SEARCH` share, and shares/saves per 100 views.
