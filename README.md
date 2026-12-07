# Editora AI

Editora is a local prototype for preparing large-print word-search book files: an interior PDF, full-wrap cover PDF, listing draft, and owner checklist. It also has a local browser panel, puzzle candidate generation through a model running on the same computer, per-word dictionary and theme warnings, and plain-language rewrite suggestions that require a human Apply action.

**Start with [START_HERE.md](START_HERE.md)** for the single documented Linux setup, exact commands, optional model installation, and test commands. The optional model is downloaded separately; the 2.5 GB weights are not in the project ZIP.

## Important limits

This is not an autonomous or publication-ready book tool. A person must review generated words, prose, facts, rights, layout, and the final files. Dictionary and model reviews are warnings, not proof of correctness; they do not remove words. Text suggestions are explicitly attributed to the local model and are not an AI detector or a substitute for any required AI-content disclosure.

There is no live publishing flow. The theme and sales hypotheses are not validated market research. The stored fact quotations have not all been independently verified. The author's name must be set before the book can pass all checks. KDP Previewer, complete book production/quality assurance, and Windows are not verified. No Windows support claim is made.

## Tests

The test commands and browser prerequisites are listed in [START_HERE.md](START_HERE.md). The browser test uses a loopback mock model and an offline catalog mode; it does not require the optional model weights.

## Quick test (about 1 minute, no model needed)

Tested on Linux with Python 3.10 and 3.12-style setups. Windows is untested.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install reportlab==4.5.1 pypdf==6.21.4 cmudict==1.1.3 websocket-client==1.9.2
python -m editora.agent doctor                         # expect: 30 puzzles, interior 43 pages
python -m unittest discover -s tests -p 'test_*.py'    # expect: Ran 54 tests ... OK
python tests/security_test.py                          # expect: RESULT: all passed
python tests/browser_test.py                           # needs google-chrome; expect: RESULT: all passed
```

`doctor` will say `llama_cpp MISSING` unless you install the full `requirements.txt`. That only affects model-assisted Create and Edit, not the tests above. The browser test rewrites screenshots under `proof/`.

Earlier validation of this same ZIP (2026-11-14, 54 unit / 10 security / 30 browser checks, all passed) is in `evidence/VALIDATION_REPORT_2026-11-14.txt`.

Re-run on 2026-12-07 on Python 3.10 without the model package: 54 unit tests, security test and browser test all passed without the model package. Model-assisted generation was not run in that check. See [START_HERE.md](START_HERE.md) for the full setup.

For the presentation walkthrough, architecture, model details and likely questions, see [DEMO_GUIDE.md](DEMO_GUIDE.md).
More options for the model: `agy_adapter/README.md` (Antigravity CLI, not offline, untested against the real CLI) and `demo_replay/README.md` (saved-answer replay).
