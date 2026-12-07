# Word-review check: historical failures and a small local-model sample

## Before: no word-review pass

The historical CP10 run used the 1.5B Qwen model. Its generated puzzles passed structural and grid checks, but there was no dictionary or theme-review feature, so known errors produced **no warnings**. Recorded examples include the nonword `FLATULCEW`; kitchen-list distractors `BUTLER`, `DECKLE`, `LADDER`, `HATCH`, `GLASS`, `HEATER`, and `INDIGENOUS`; and bird-list distractors `SHEEP`, `TURKEY`, `PANDA`, `WATERFALL`, `RABBIT`, `OCTOPUS`, `TURTLE`, and `DOLPHIN`. An earlier accepted bird puzzle also included `SHEEP` and `RABBIT`. These are documented in [`e2e_clean_zip_run_2026-11-12.json`](e2e_clean_zip_run_2026-11-12.json).

The baseline therefore has known missed errors, but no review outputs from which to calculate a false-positive rate. “No warnings” meant the reviewer was absent—not that the words were correct.

## After: 26 labeled examples

I ran the new checks on 26 curated words from two narrow themes, using CMUdict 1.1.3 and the local Qwen3 4B Q4 model at temperature 0. The detailed word-by-word results, human labels, reasons, and warnings are in [`word_review_evaluation.json`](word_review_evaluation.json); the repeatable command is `python evidence/run_word_review_evaluation.py` while the model server is running on `127.0.0.1:8088`.

The dictionary flagged `FLATULCEW` as not found and missed no labeled nonword in this sample. It also flagged valid English `DECKLE`, a dictionary false positive because CMUdict does not contain this less-common word.

For theme review, the model flagged 12 human-labeled off-theme words: `SHEEP`, `RABBIT`, `TURKEY`, `PANDA`, `WATERFALL`, `OCTOPUS`, `TURTLE`, `DOLPHIN`, `BUTLER`, `LADDER`, `HATCH`, and `INDIGENOUS`. There were no false-positive theme warnings on the 11 human-labeled on-theme words. The model missed one off-theme word, `GLASS` (a theme false negative), and returned “uncertain” for `DECKLE`, which requires a human check. No model errors or unavailable verdicts occurred. Overall, 14 words received at least one warning; `DECKLE` had both a dictionary warning and an uncertain theme verdict. Of the 24 available binary theme verdicts, 23 matched the human labels; uncertain verdicts are not counted as binary misses.

## Limits

This is a tiny, hand-labeled check, not a benchmark or a reliable estimate of real-world accuracy. Labels were assigned in this script from the narrow theme names; they were not independently reviewed, and relevance can be subjective. The model can still miss off-theme words, as `GLASS` shows; dictionary coverage can reject valid words, as `DECKLE` shows. Warnings stay visible for a person to review and never remove words.
