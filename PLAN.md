# Editora AI - current plan (12 Nov 19:20 IST)

Goal: an automated pipeline that researches a print-on-demand theme, makes a usable book, edits it honestly, checks it, and hands it over. Theme: large-print word search (a hypothesis; weak third-party evidence only). Checkpoint, not complete. Not autonomous. Not sale-ready. History is in CHANGELOG.md.

## Stage map (current)
| Stage | State | Remaining |
|---|---|---|
| Research | Stored evidence (weak, fixed in code). Human-pasted URL ingest with SSRF guard. Open Library catalog lookup, one request per button press, cached, labelled "not sales, not demand". | No automatic search or demand data source. Needs a person-chosen source with terms read. |
| Draft text | Stored text written by an AI assistant. Create page and `agent generate` call an owner-configured OpenAI-compatible model server, check the output, and stage candidates for review (themes.json changes only when a person accepts). First REAL model run done 12 Nov 19:14 with Qwen2.5-1.5B-Instruct Q4 (Apache-2.0) on the Linux test environment CPU: see evidence/real_model_run_2026-11-12.json. | Small-model quality is weak (copied the prompt example, a misplaced word). Not run on the user's laptop or Windows. A better model needs the user's hardware/endpoint. |
| Facts | 20 lines with URL and quote. Automated quote check is built (off by default, `--live`). Live run 12 Nov 06:47 IST: 15 found, 5 unverified (HTTP 403). | The 5 blocked pages need a human or another source. |
| Edit | Phrase lint only. blader/humanizer (MIT) used as a checklist, never to hide AI origin. | Model edit pass needs a backend. Humanizer repo candidate chosen (blader/humanizer); owner has not confirmed. |
| Build | Done: 42-page 8.5x11 interior, answer key, full-wrap cover (typographic). | No KDP previewer run. |
| Check | Done for 7 verified KDP help-page rules. Author name unset gives "needs your input". | Re-verify rules later. |
| Pack | listing.md, OWNER_STEPS.md (reference only). | Pricing and rights review. |
| Publish | UNAVAILABLE: not implemented, not live-tested. KDP automation terms unresolved. | No publication route. |
| Auto-debug | Readable config errors, retry on placement failure, job log, recovery tests. | More failure classes as found. |

## Owner-needed
Author name. Laptop/model access (ask only after results, if a local run is wanted). Confirm the humanizer repo.

## Tests
Clean extract of the CP9 zip, Linux test environment: 32 unit tests and the security test pass in a new venv (reportlab 4.5.1, pypdf 6.21.4). The browser test (needs Chrome) passed from the same extract using the system Python 3.10, not inside that venv. Windows not run.

## Honest limits
No income or sales claims. Text is AI-written and must be disclosed. Royalties lag about 60 days. No publication yet.
