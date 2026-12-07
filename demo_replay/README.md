# Demo replay (no model needed)

`replay_server.py` plays back saved model answers so the Create and Edit pages can be shown without running Qwen. The answers were written by an AI assistant (acting as the model), not by Qwen3-4B. Tell the audience it is a replay.

1. `python demo_replay/replay_server.py`
2. `python -m editora.ui 8765`, open http://127.0.0.1:8765
3. Create page: endpoint `http://127.0.0.1:8088`, model name `replay`, Test connection.
4. Brief, typed exactly: `large-print word search puzzles for seniors, 8 to 14 simple words each, gentle everyday themes`
5. Edit page: Introduction and How to play use the default text (unchanged from the repo), so they get a saved suggestion.

Other briefs or edited text get a 503 and the app's normal "cannot reach model" message.
This does not replace running the real model on your own laptop.
