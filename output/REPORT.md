# Editora AI run report

Interior pages: 43

## Stages (ran / what we can say about the result)
- load_config: read. config.json and metadata.json read.
- load_text: no generator. Text was written by an AI assistant earlier and stored in data/themes.json. No model is called by this tool. No human has reviewed it.
- research: stored evidence, weak. Shows evidence gathered earlier; does not search the web. Industry data covers children's activity books only. Theme is a hypothesis, not a proven seller.
- facts: quoted, agent-verified. 20 fact lines each have a source URL and a quote the agent matched against the live page on 11 Nov (see data/source_manifest.json). No other person has checked them.
- quote_check: not run. Live quote check is off in this default run (needs internet); it was not run here. A separate live run is stored at evidence/live_quote_check_2026-11-12.json. Enable with: python -m editora.agent run OUT --live
- edit_lint: phrase lint only. 0 stock-phrase hit(s). This run did not apply any model edit suggestion. The optional local editor shows suggestions for a human to apply; neither feature detects AI authorship.
- build: files generated. 43-page interior and a full-wrap cover. Looks checked on rendered pages by the agent. Not opened in KDP's previewer.
- check: needs your input. author name not set (owner must provide it). 6 item(s) could not be verified (see report).
- pack: files written. listing.md and OWNER_STEPS.md for a manual upload. The upload steps have not been tried by a person.
- publish_live: unavailable in this build. Not implemented and not live-tested. This does not claim KDP bans automation; the terms are unresolved.
- handoff: waiting for the owner. Owner reviews the files and any blocking items.

## Open items
- Theme is a hypothesis: evidence for large-print word search for seniors is weak (third-party blogs).
- A person still needs to read and approve the book text. AI-generated content must be disclosed truthfully where required.
- Needs input: author name not set (owner must provide it)

## Checks
- [OK] page count 43 within 24-828
- [WARN] page-count range depends on ink/paper/trim: 24-828 shown for paperback trim sizes; exact range depends on ink/paper/trim, so a pass is not proof
- [OK] all pages 8.5x11.0 in (no-bleed layout)
- [OK] 86 font reference(s) checked; not embedded: none
- [OK] no raster images in interior (vector only); DPI check not applicable
- [OK] cover 17.347x11.250 in vs formula 17.347x11.250 (white paper, 43 pages)
- [OK] cover fonts embedded (not embedded: none)
- [OK] cover is one page
- [OK] title+subtitle 91 chars; rule: Your title and subtitle together must be fewer than 200 characters
- [OK] description present
- [OK] AI-disclosure draft covers text/images/translation (owner answers KDP truthfully)
- [NEEDS_INPUT] author name not set (owner must provide it)
- [WARN] not verified: Inside/outside margin sizes for this page count (KDP sets minimums by page count; confirm in KDP's previewer)
- [WARN] not verified: Keyword count/length and category rules
- [WARN] not verified: Spine text minimum page count and barcode area size on the back cover
- [WARN] not verified: Whether KDP accepts 8.5x11 black-and-white at the printing cost you expect (use KDP's own price calculator)
- [WARN] not verified: KDP Terms on automated account access: official page not readable by our fetcher; no automation of KDP pages is included in this kit
