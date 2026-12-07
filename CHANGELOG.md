# Editora AI changelog (history; the current plan is PLAN.md)

## Update 12 Nov 05:15
Added: automated quote-check stage (editora/verify.py, off by default, needs internet; unit-tested on a local fixture server). Live run: 16 of 20 quotes found, 4 source sites block the tool (403) and stay "unverified" in the report. A bad quote (glacier) was caught and fixed. Generation backends now expose generate_themes(), which raises a clear "unavailable" error for both existing backends.
Still missing: live research stage, model backend.

## Update 12 Nov 05:15 (2)
Added: netguard.py (SSRF-guarded fetch: http/https only, no URL credentials, blocks loopback/private/link-local/multicast/reserved, rechecks every redirect, pins the checked IP, byte/time/redirect limits); ingest.py (public page -> evidence record with URL, tier, retrieval time, page SHA-256, status quote_found / quote_not_found / fetch_failed; meaning text says it is not proof a claim is true or that anything sells); UI form on the Research page; OpenAICompatBackend (optional, owner-configured endpoint such as local Ollama; no default URL or key; validated output labelled model-generated, unreviewed; contract tested on a mock server only, no real inference run).
Tests: 19 unit, 14 browser checks, 10 security checks pass.
Known gaps: no automatic search of the web for sources (a person supplies URLs); DNS rebinding mitigated by IP pinning but not formally tested; the model connector is unrun against a real model.

## Update 12 Nov 05:21
- Research view: blog numbers (score, BSR, price, royalty) are marked "as reported by the blog, unverified". The headline-only Publishers Weekly item moved to "Unverified leads (page not read)". Strength is fixed at "weak" in code; source tier or count never upgrades it. Evidence records carry a purpose (market_demand / fact_source / ui_test_example); only market_demand records are counted as market evidence, and the UI sample is marked example-only.
- Source discovery decision: not built. The free public APIs I know of (for example book catalogs) do not hold sales or demand data, and I have not verified any API's terms of use. Adding "discovery" without data that answers the demand question would be autonomy in name only. Candidates to check next, with terms read first: a public book-metadata API for comparable-title counts (not sales).

## Update 12 Nov 05:23
Recovery: a corrupt or missing config.json, metadata.json or themes.json now stops the run with a plain message naming the file and the fix (new stage load_config); invalid puzzles block with the reason; re-running after the fix in the same output folder recovers. 24 unit tests (4 new recovery tests), browser and security tests pass.

## Update 12 Nov 06:17
Clean-extract check: unzip into a new folder, new venv, `pip install -r requirements.txt` (reportlab 4.5.1, pypdf 6.21.4 resolved), all 24 unit, 10 security and browser tests pass. Dependency ranges widened accordingly. Automatic source discovery is still not built (see 05:21 note). Not sale-ready: theme is a hypothesis, author unset, no KDP previewer run, no pricing check.

## Update 12 Nov 06:21
Added catalog leads: editora/leads.py queries Open Library's public search API (terms read 12 Nov: free, no key, human-triggered low-volume use, 1 request/second, cache, no scraping). One request per button press, cached on disk, never looped. Results are catalog entries (titles, years, editions), shown with the label "Not sales, not demand; self-published books only partly covered". Example run: 14,892 catalog entries match "large print word search", which says the catalog holds many such titles, not how they sell. Not wired into any claim or strength rating. Still not built: automatic multi-source research, real model run. Not autonomous; not sale-ready.

## Update 12 Nov 11:10
Added editora/generate.py and `agent generate`: stages model-generated candidates in data/generated_themes.json with screening (placement check, unsourced fun facts removed, API key from environment only). 4 new unit tests with a mock server (29 total). No real model run. themes.json is never modified.

## Update 12 Nov 11:12
Generator hardening: model output is data only (whitelisted keys, max 40 puzzles, length and control-character limits, http/https URLs without credentials, grid placement); atomic write to a fixed path that refuses symlinks; endpoint must be http(s) and the host the brief was sent to is recorded; the API key is never written. 31 unit tests with a mock server. Still no real model run.

## Update 12 Nov 19:20
Prototype 1: new Create page (set model address, Generate, review candidates, accept into the puzzle list with a backup, then Run). Config save no longer drops model settings. Connector now asks for schema-constrained JSON, retries up to 3 times with the error, and uses a neutral example. First real model run (Qwen2.5-1.5B Q4, Apache-2.0, CPU): evidence/real_model_run_2026-11-12.json. Browser test now covers Create > Generate > Accept > Run (mock model by default; set EDITORA_E2E_ENDPOINT/EDITORA_E2E_MODEL for a real one; the real-model pass is saved as proof/ui_create_candidates_real_model.png).

## Update 12 Nov 19:30
Added START_HERE.md (exact setup, model not bundled, what is tested), `agent doctor`, and a Create-page Test connection button that sends no brief. 32 unit tests.

## CP10
- Generate: when some puzzles fail format checks after 3 tries, the valid ones are kept (invalid ones dropped, never repaired); all-invalid still errors. Create page message says format checks only; dropped puzzles are listed under the candidates. New tests/test_salvage.py.
- Clean-zip end-to-end run recorded (evidence/e2e_clean_zip_run_2026-11-12.json, run on CP9 code before this change); START_HERE states measured model reliability.
- Candidate tick boxes now start unticked; the page says to tick only puzzles where every word fits.
- tests/browser_test.py: ticks the candidate boxes itself now (they start unticked).


## CP10 local book-tool update (13 Nov)

Added non-destructive CMUdict checks and temperature-zero local per-word theme review; warnings are visible and never remove words. Added local plain-language rewrite suggestions for the introduction, how-to-play text, back-cover description, and puzzle notes, with preview, explicit Apply, stale-source checks, and symlink-safe writes. Added the optional Qwen3 4B GGUF downloader with HTTPS-host restrictions, exact size/SHA-256 verification, atomic no-follow installation, and failure-path tests. Setup is consolidated to Linux; Windows is explicitly untested. Browser testing keeps the candidate checkboxes unticked until the test deliberately selects them, and now permits only the loopback Chrome DevTools origin. The curated model-review run and limitations are in evidence/word_review_evaluation.md and evidence/word_review_evaluation.json. Final clean-extraction validation passed: 53 unit tests, 10 HTTP-security checks, and 30 browser checks. The known legacy ResourceWarnings remain; complete output is delivered separately.
