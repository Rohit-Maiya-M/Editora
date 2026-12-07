# Editora AI: presentation guide (plain words)

Everything below is taken from the code in this repo. Where something is not built or not tested, it says so. Say those parts out loud in the talk; they make the project look honest, not weak.

## 1. One-sentence pitch

Editora AI is a local program that prepares a large-print word-search book for Amazon KDP: it builds the puzzle PDF, the cover, a listing draft and a checklist, and it can use a small AI model running on the same computer to suggest puzzles, flag bad words, and propose text edits. A human approves everything.

## 2. What it does, in the order it runs (editora/agent.py, `run_all`)

1. **load_config / load_text**: reads `config.json`, `metadata.json` and the puzzle text from `data/themes.json` (30 themes, each with 8 to 14 words).
2. **research**: shows stored evidence about whether the theme sells. It does not search the web while running, and it says the evidence is weak.
3. **facts**: every "Fun fact" line needs a source URL and a quoted sentence. Optional live check (`--live`) fetches the page and confirms the quote is on it.
4. **edit_lint**: flags stock AI-sounding phrases. It is a phrase checker, not an AI detector.
5. **build**: draws the puzzles and builds a 43-page interior PDF and a full-wrap cover PDF with ReportLab (`build.py`, `wordsearch.py`).
6. **check**: opens the PDFs with pypdf and checks fonts embedded, page count, sizes, metadata (`check.py`, rules in `rules.py`).
7. **pack**: writes `listing.md` and `OWNER_STEPS.md` for a manual upload.
8. **publish_live**: not implemented. Deliberately returns "unavailable". The app has no Amazon login.

Each stage records two things: did it run, and what can honestly be said about the result (`joblog.py`). That is why the report says things like "files generated" and not "ready to publish".

## 3. Code map

| File | Job |
|---|---|
| `editora/agent.py` | Runs the stages, retries, writes the report and job log |
| `editora/wordsearch.py` | Places words in a 13x13 grid. Same seed gives the same puzzle |
| `editora/build.py` | Makes the interior and cover PDFs |
| `editora/check.py`, `rules.py` | Pre-upload checks and the KDP rules used (each marked verified or unverified) |
| `editora/backends.py` | Talks to the local model server; also validates puzzle input |
| `editora/generate.py` | Asks the model for candidate puzzles, screens them, runs word review |
| `editora/review.py` | Word warnings: dictionary (CMUdict) plus model theme check |
| `editora/textedit.py`, `lint.py` | Model rewrite suggestions that need a human "Apply"; phrase lint |
| `editora/ui.py` | Browser control panel on 127.0.0.1 (Overview, Research, Create, Edit text, Puzzles) |
| `editora/netguard.py`, `ingest.py`, `verify.py` | Safe fetching of public pages and quote checking |
| `editora/model_download.py` | Optional download of the model file with size and hash check |
| `editora/storage.py` | Safe file writes (refuses symlinks) |
| `tests/` | 54 unit tests, a security test and a browser test |

## 4. The AI part: architecture

- The program is **not** one big AI. It is ordinary Python with a model plugged in at three narrow points. The model never publishes, never edits the book without approval, and never removes words.
- **Model**: Qwen3-4B, quantised to 4 bits (file `Qwen3-4B-Q4_K_M.gguf`, about 2.5 GB), Apache-2.0 licence. Source: the official Qwen3-4B-GGUF page on Hugging Face (linked in `evidence/EXTERNAL_MODEL_SOURCES.md`).
- **Why this model**: small enough to run on a normal laptop CPU with no GPU, free, open licence, and no data leaves the computer. An earlier 1.5B Qwen model made nonsense words (for example `FLATULCEW`) and off-theme words, which is why a 4B model plus a review step was added.
- **How it is run**: `llama-cpp-python` starts a local server at `http://127.0.0.1:8088` that speaks the OpenAI-style chat API. Editora only accepts loopback addresses (`backends.py`), so it cannot be pointed at an outside service by mistake.
- **Three model calls** (all in `backends.py`):
  1. Generate puzzles: temperature 0.4, answer forced into a JSON shape, up to 3 tries.
  2. Review each word for theme fit: temperature 0, so it is repeatable.
  3. Suggest a text rewrite: temperature 0, shown as a suggestion only.
- **Checks around the model** (this is the main idea to explain): model output is screened for structure (word length, grid fit, valid source URL), every word is looked up in the CMUdict dictionary, and the model is asked per word "does this fit the theme?". Warnings are shown; a person decides.
- "Model aware" in plain words: the code knows which model and server it is talking to, labels every candidate "model-generated, unreviewed", records the backend name in its output, and tells the user when the model is unreachable instead of faking an answer.

## 5. What is real and what is not (say this clearly)

Real and tested (unit, security and browser tests pass, mock model for the browser test):
- Book PDF and cover generation, file checks, retries, job log, control panel, safe input handling.

Tested only in small ways:
- The word-review with Qwen3-4B was tried on 26 hand-labelled words (`evidence/word_review_evaluation.md`): it flagged 12 off-theme words, missed 1 (`GLASS`), and the dictionary wrongly flagged 1 valid rare word (`DECKLE`). That is a tiny sample, not a benchmark.

Not built or not verified:
- Live publishing to KDP (not implemented). Automatic live market research. Windows. KDP Previewer acceptance. Independent checking of the stored fun-fact quotes. A model that always writes good puzzles: it does not.

## 6. Five-minute demo script

Before the class (at home, with internet):
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        # builds llama-cpp-python, needs a compiler and cmake
python -m editora.model_download       # one time, 2.5 GB
python -m llama_cpp.server --model models/Qwen3-4B-Q4_K_M.gguf --host 127.0.0.1 --port 8088 --n_ctx 4096
python -m editora.ui 8765              # second terminal
```
Then run through the whole demo once so you know how long the model takes on your laptop.

In the talk:
1. Overview page: enter the author name, run the pipeline, show the stage table with honest verdicts. Open `output/interior.pdf` and the cover.
2. Create page: set endpoint `http://127.0.0.1:8088` and model `Qwen3-4B-Q4_K_M.gguf`, press Test connection, then Generate. Point at the warnings next to each word.
3. Edit page: ask for a rewrite, show it is only a suggestion, press Apply.
4. Say what is not done (section 5).

Backup if the model is slow or crashes: the Overview run works with no model at all, and `proof/` has screenshots of every page, including a real-model run.

## 7. Likely questions and honest answers

- **Is it fully autonomous?** No. It prepares files and a checklist; a human reviews and uploads. Publishing is deliberately not implemented.
- **Why not call ChatGPT or another API?** Cost ($0), privacy, and control. The code only accepts a model on the same computer.
- **Why a small model?** It runs on ordinary hardware. The trade-off is quality, so the code adds a dictionary check and a theme check and keeps a human in the loop.
- **How do you know the output is right?** We do not fully. Structure is checked by code, words by dictionary and model, facts by quoted sources. A person still reads the book.
- **What stops it making things up?** Fun facts without a source URL and quote are removed. Quotes can be checked against the live page. Made-up words are flagged by the dictionary check.
- **Does it hide that AI was used?** No. The listing draft includes an AI-disclosure section for the owner to answer truthfully on KDP.
- **Does it break Amazon's rules?** It never touches Amazon. It only prepares files.
- **What would you do next?** Live market research, a larger labelled test set, Windows support, and testing the PDFs in KDP Previewer.
- **Who built what?** (Answer truthfully about your own contribution and which parts an AI coding assistant wrote.)

## 8. Other ways to run the model (added later)

- **Antigravity CLI adapter** (`agy_adapter/`): lets Editora use Google's Antigravity CLI as the model. Not offline: prompts go to Google through your account. Written from Google's headless-mode docs and tested only against a fake CLI, so run the checks in `agy_adapter/README.md` before using it in front of people.
- **Replay mode** (`demo_replay/`): plays saved answers for one fixed brief, no model running. It is a replay, say so.
- The offline Qwen path in section 6 is still the only one where nothing leaves the computer.
