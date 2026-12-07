# Antigravity CLI as Editora's model (adapter)

What this is: a small local program that lets Editora use Google's Antigravity CLI (`agy`) instead of Qwen. Editora keeps talking to `http://127.0.0.1:8088` as before. The adapter turns each of Editora's three calls (generate puzzles, review words, suggest an edit) into one `agy -p ... --output-format json --json-schema ...` run (headless mode, documented at https://antigravity.google/docs/cli/headless/ and https://antigravity.google/docs/cli/reference/).

## Read this first

- **Tested only against a fake `agy`** (`fake_agy.py`) that copies the documented JSON format. It has NOT been run against the real CLI. Run the check in step 3 before relying on it.
- **Not offline.** Your brief, puzzle words and book text go to Google through your Antigravity account, and may use account credits (`/credits` inside `agy`). Do not call this "runs fully on your computer" in the talk. The Qwen path is the offline one.
- The CLI is an agent that can use tools. The adapter asks it not to, passes no permission-skipping flag, and runs it in an empty temporary folder. Editora still validates every answer itself.
- Each call may take several seconds. Review makes one call per puzzle (about 5 for a normal batch).

## Setup (one time)

1. Install Antigravity CLI from its official docs (https://antigravity.google/docs/cli/), run `agy` once interactively and sign in. Headless mode uses those cached credentials.
2. Check headless works: `agy -p "Say hi in one word" --output-format json` should print one JSON line with `"status":"SUCCESS"`.
3. Check structured output works:
   - Linux/macOS: `agy -p "Give a fruit as {name}" --output-format json --json-schema '{"type":"object","properties":{"name":{"type":"string"}},"required":["name"]}'`
   - Windows PowerShell: write that schema into `schema.json` first, then `agy -p "Give a fruit as {name}" --output-format json --json-schema schema.json`
   Look for `structured_output` in the result. If it is missing, stop; the adapter would fall back to the plain `response` text, which Editora's JSON parser may reject.

## Run

Terminal 1 (from the project folder, virtual environment active):
- Linux/macOS: `python agy_adapter/agy_openai_adapter.py`
- Windows: `python agy_adapter\agy_openai_adapter.py` (if `agy` is not on PATH: `$env:AGY_CMD="C:\path\to\agy.exe"`)

Optional: `AGY_MODEL` (a name from `agy models`) and `AGY_PORT`.

Terminal 2: `python -m editora.ui 8765`, open http://127.0.0.1:8765, Create page: endpoint `http://127.0.0.1:8088`, model name `antigravity-cli`, Test connection, Generate.

Do not run this at the same time as `llama_cpp.server` or the replay server: they use the same port 8088.

## Fallbacks

- Offline real model: Qwen3-4B (see START_HERE.md).
- No model at all: `demo_replay/` plays saved answers for one fixed brief (say it is a replay).

## What the talk should say

"Editora talks to any OpenAI-style model server on this computer. I used a small local Qwen model for the offline path, and an adapter lets it use Google's Antigravity CLI instead. With the CLI, prompts go to Google."
