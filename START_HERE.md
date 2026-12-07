# Editora AI — start here

Editora is a local prototype that builds large-print word-search book files and provides a browser panel for editing and review. It is not autonomous or ready to publish. The project ZIP does not contain model weights.

## Tested environment and requirements

The final project is being validated on Linux with Python 3.12.3. This is the only setup path documented here; Windows is untested, and no Windows compatibility claim is made. The clean install used ReportLab 4.5.1, pypdf 6.21.4, CMUdict 1.1.3, llama-cpp-python 0.3.36, and websocket-client 1.9.2, pinned in `requirements.txt`. The model runtime builds `llama-cpp-python` locally, so installation needs a C/C++ compiler, CMake, and internet access to download the Python packages. It is CPU-capable and does not require a GPU. Plan for a few gigabytes for the model plus build space if you choose model-assisted generation.

## Install and run the app (Linux)

From a terminal, install Linux build prerequisites, extract the project ZIP, and change into the extracted `editora-ai` folder:

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-dev build-essential cmake libopenblas-dev
cd /path/to/extracted/editora-ai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
CMAKE_ARGS="-DGGML_BLAS=ON -DGGML_BLAS_VENDOR=OpenBLAS" python -m pip install -r requirements.txt
python -m editora.agent doctor
python -m editora.ui 8765
```

Open `http://127.0.0.1:8765` in a browser on the same computer. On Overview, enter the author name, save it, and run the pipeline. Output files are linked on the page and written under `output_ui/`. The app binds to loopback only.

The doctor checks packages and reports when an optional model endpoint has not been configured. Core project functions work without model weights or a running model server. If the Create or Edit page cannot reach a model, it shows a readable local-server error; start the server below or use the app without those optional functions. Do not point model settings at a public network service: only localhost/loopback endpoints are accepted.

## Optional local model for generation, review, and editing

This step downloads a free public 2.5 GB model file only when you explicitly run the downloader. It does not create an account or call an external inference API. The downloader writes only under the project’s `models/` directory, refuses symlinks/existing unverified files, and checks the exact file size and SHA-256 before installation.

```bash
python -m editora.model_download
```

The downloaded file is `models/Qwen3-4B-Q4_K_M.gguf` (2,497,280,256 bytes; SHA-256 `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`). The official [Qwen3 4B GGUF model card](https://huggingface.co/Qwen/Qwen3-4B-GGUF) and its [Apache License 2.0](https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/LICENSE) are linked in `evidence/EXTERNAL_MODEL_SOURCES.md`. Model source and license were checked; the model itself is not bundled.

In a second terminal, from the project folder with the virtual environment active, start the server on loopback:

```bash
source .venv/bin/activate
python -m llama_cpp.server --model models/Qwen3-4B-Q4_K_M.gguf --host 127.0.0.1 --port 8088 --n_ctx 4096
```

In Editora's Create page, set endpoint `http://127.0.0.1:8088` and model name `Qwen3-4B-Q4_K_M.gguf`, save, test the connection, then generate. For text editing, open Edit, choose a supported text field, request a suggestion, inspect it, and press **Apply this suggestion** only if you approve it. The model review uses temperature 0; results can still be mistaken. Every flagged word stays in the candidate list until a person chooses what to do.

If the file is missing, the downloader failed, or the server is stopped, no automatic download or external fallback occurs. The app reports that it cannot reach the local model server. Check that the downloaded file exists and the server command is still running. If installation fails while building `llama-cpp-python`, copy the full error output; do not silently substitute a remote model.

To rerun the small illustrative word-review evaluation while that server is running, execute `python evidence/run_word_review_evaluation.py`. It sends only the labeled sample words to `127.0.0.1:8088` and replaces `evidence/word_review_evaluation.json`. The sample is a check of these examples, not a general benchmark.

## Tests

With the virtual environment active, run the complete unit suite:

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

The browser test needs Google Chrome or Chromium available as `google-chrome`, and the `websocket-client` dependency is installed by `requirements.txt`:

```bash
python tests/security_test.py
python tests/browser_test.py
```

The security test checks traversal, cross-origin POST, bad Host, and HTML escaping. The browser test uses a temporary project copy, a loopback mock model, and offline catalog behavior; it does not need the 2.5 GB model. It ticks the candidate boxes before accepting them. It creates browser-test screenshots under `proof/`.

## Known gaps

Past tests showed the 1.5B Qwen model producing malformed or off-theme words, including `FLATULCEW`; format checks alone did not detect these problems. The 4B model and warning pass improve the review workflow but do not make generation reliable. The small human-labeled evaluation in `evidence/word_review_evaluation.json` is illustrative, not a benchmark. A person must read and approve the book.

Automated live research, complete book production and quality assurance, KDP Previewer testing, publishing, Windows support, and use on other people's computers are not completed or verified. Stored fact quotations still need independent verification; author, rights, pricing, proofing, and disclosure decisions remain with the owner. The Humanizer GitHub repository was not accessed or used, and its license was not checked. No claim of AI detection is made; this editing feature does not replace KDP disclosure.
