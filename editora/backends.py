"""Local-only text backends for puzzle generation, review, and editing."""
import ipaddress
import json
import os
import re
import urllib.parse
import urllib.request


class BackendUnavailable(RuntimeError):
    pass


class NullBackend:
    name = "none"

    def generate_themes(self, brief):
        raise BackendUnavailable("No generation backend: nothing can write new puzzles automatically.")

    def load_themes(self):
        raise BackendUnavailable("No text-generation backend is configured. Put a themes.json in a folder and use FileBackend.")


class FileBackend:
    name = "file"

    def __init__(self, folder):
        self.folder = folder

    def generate_themes(self, brief):
        raise BackendUnavailable("FileBackend only reads stored text; it cannot generate.")

    def load_themes(self):
        path = os.path.join(self.folder, "themes.json")
        if not os.path.exists(path):
            raise BackendUnavailable(f"{path} not found")
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except ValueError as e:
            raise BackendUnavailable(f"themes.json is not valid JSON: {e}") from e
        except OSError as e:
            raise BackendUnavailable(f"themes.json could not be read: {e}") from e


def _validate_local_endpoint(endpoint):
    """Accept only HTTP(S) endpoints on literal loopback or localhost."""
    try:
        p = urllib.parse.urlsplit(endpoint or "")
        host = p.hostname
        port = p.port
    except (TypeError, ValueError) as e:
        raise BackendUnavailable("Model endpoint is invalid; use http://127.0.0.1:PORT or http://localhost:PORT.") from e
    if p.scheme not in ("http", "https") or not host or p.username or p.password or p.query or p.fragment:
        raise BackendUnavailable("Model endpoint must be an HTTP(S) loopback address without credentials, query, or fragment.")
    if p.path not in ("", "/"):
        raise BackendUnavailable("Model endpoint must be the local server root (no URL path).")
    if "%" in host:
        raise BackendUnavailable("Model endpoint must use localhost or a literal loopback IP address.")
    local = host.lower() == "localhost"
    if not local:
        try:
            local = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local = False
    if not local:
        raise BackendUnavailable("Model access is restricted to this computer. Use 127.0.0.1, ::1, or localhost.")
    return p.geturl().rstrip("/")


def validate_themes(themes):
    """Returns (errors, warnings). Errors block a build; warnings are for the owner."""
    errs, warns, seen = [], [], set()
    if not isinstance(themes, list) or not themes:
        return ["themes must be a non-empty list"], []
    if len(themes) > 200:
        return ["themes must contain no more than 200 puzzles"], []
    for i, t in enumerate(themes, 1):
        if not isinstance(t, dict):
            errs.append(f"Puzzle {i}: must be an object")
            continue
        name = t.get("title")
        if not (isinstance(name, str) and name.strip() and len(name) <= 100 and not re.search(r"[\x00-\x1f\x7f]", name)):
            errs.append(f"Puzzle {i}: missing or invalid title")
            continue
        norm_name = name.strip().casefold()
        if norm_name in seen:
            errs.append(f"Puzzle {i} '{name}': duplicate title")
        seen.add(norm_name)
        words = t.get("words")
        if not isinstance(words, list) or not 8 <= len(words) <= 14:
            errs.append(f"Puzzle '{name}': needs 8 to 14 words")
            continue
        normal_words = []
        for word in words:
            if not (isinstance(word, str) and word.isalpha() and word.isascii() and 3 <= len(word) <= 11):
                errs.append(f"Puzzle '{name}': word {word!r} must be 3 to 11 letters A-Z")
            else:
                normal_words.append(word.upper())
        if len(set(normal_words)) != len(normal_words):
            errs.append(f"Puzzle '{name}': repeated word")
        note = t.get("note", "")
        if not isinstance(note, str) or len(note) > 300 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", note):
            errs.append(f"Puzzle '{name}': note must be plain text of 300 characters or fewer")
        if isinstance(note, str) and note.startswith("Fun fact") and not t.get("source"):
            warns.append(f"Puzzle '{name}': fact line has no source URL")
    return errs, warns


class OpenAICompatBackend:
    """Connector for an OpenAI-compatible server bound to this computer only."""
    name = "openai-compatible, local"

    def __init__(self, endpoint, model, api_key=None, timeout=120):
        if not endpoint or not model:
            raise BackendUnavailable("model_endpoint and model_name must both be set in config.json")
        if api_key:
            raise BackendUnavailable("API keys are not supported. Use a free model server running on this computer.")
        self.endpoint = _validate_local_endpoint(endpoint)
        if not isinstance(model, str) or not model.strip() or len(model) > 100 or re.search(r"[\x00-\x1f\x7f]", model):
            raise BackendUnavailable("model_name must be a non-empty plain-text name of at most 100 characters.")
        self.model = model.strip()
        self.api_key = None
        self.timeout = max(1, min(int(timeout), 300))
        self.dropped = []

    def load_themes(self):
        raise BackendUnavailable("This backend generates; call generate_themes(brief).")

    SYSTEM = (
        "You generate word-search puzzle candidates. Return only a JSON object with key puzzles. "
        "Each puzzle has a concise title, 8 to 14 distinct real English single words, each 3 to 11 letters A-Z, "
        "all clearly related to the brief and the exact theme. Use familiar concrete words; do not invent words, "
        "include unrelated distractors, titles from the example, spaces, hyphens, or trivia. Leave note empty. /no_think"
    )
    SCHEMA = {"type": "object", "properties": {"puzzles": {"type": "array", "items": {
        "type": "object", "properties": {"title": {"type": "string"}, "words": {"type": "array", "items": {"type": "string"}}, "note": {"type": "string"}},
        "required": ["title", "words"]}}}, "required": ["puzzles"]}
    REVIEW_SYSTEM = (
        "You are a strict word-list reviewer. For every supplied word, judge only whether it is a real English word "
        "and has a clear, direct connection to the given puzzle theme. The dictionary check is separate; do not judge spelling. "
        "Use on_theme only for a clear connection, off_theme when the word is unrelated, and uncertain when evidence is weak. "
        "Do not force a positive answer. Return JSON only: {\"words\":[{\"word\":string,\"verdict\":\"on_theme\"|\"off_theme\"|\"uncertain\",\"reason\":string}]}. "
        "Return exactly one result for each input word, preserving its spelling. Keep reasons brief and factual. /no_think"
    )
    REVIEW_SCHEMA = {"type": "object", "properties": {"words": {"type": "array", "items": {
        "type": "object", "properties": {"word": {"type": "string"}, "verdict": {"type": "string", "enum": ["on_theme", "off_theme", "uncertain"]}, "reason": {"type": "string"}},
        "required": ["word", "verdict", "reason"]}}}, "required": ["words"]}
    EDIT_SYSTEM = (
        "You suggest a plain-language edit for a book. Improve clarity, directness, and natural flow; prefer common words, "
        "specific verbs, and concise sentences. Remove filler, inflated claims, stock marketing phrases, and repetitive transitions. "
        "Preserve meaning, all facts, numbers, names, attributions, and the writer's intended tone. Do not add claims, remove cautions, "
        "or describe or disguise AI origin. This is an editing suggestion, not an AI detector and not a replacement for any AI-content disclosure. "
        "Return only JSON: {\"suggestion\":\"...\"}. /no_think"
    )
    EDIT_SCHEMA = {"type": "object", "properties": {"suggestion": {"type": "string"}}, "required": ["suggestion"]}

    @staticmethod
    def _json_from_text(text):
        if not isinstance(text, str):
            raise BackendUnavailable("Local model returned no text.")
        text = text.strip()
        # Models may include a short preamble despite the JSON-only instruction.
        starts = [p for p in (text.find("{"), text.find("[")) if p >= 0]
        if not starts:
            raise BackendUnavailable("Local model did not return JSON.")
        start = min(starts)
        end_char = "}" if text[start] == "{" else "]"
        end = text.rfind(end_char)
        if end < start:
            raise BackendUnavailable("Local model returned incomplete JSON.")
        try:
            return json.loads(text[start:end + 1])
        except ValueError as e:
            raise BackendUnavailable(f"Local model returned invalid JSON: {e}") from e

    def _chat(self, system, user, temperature, schema, max_tokens=1200):
        body = json.dumps({
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object", "schema": schema},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint + "/v1/chat/completions", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                payload = response.read(2_000_001)
        except Exception as e:
            raise BackendUnavailable(
                f"Cannot reach local model server at {self.endpoint}: {type(e).__name__}. "
                "Start the server on 127.0.0.1 and verify its model file is available.") from e
        if len(payload) > 2_000_000:
            raise BackendUnavailable("Local model response exceeded the 2 MB limit.")
        try:
            data = json.loads(payload)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise BackendUnavailable("Local model server returned an unexpected response.") from e
        return self._json_from_text(content)

    def _ask(self, brief, hint=""):
        user = str(brief)[:2000]
        if hint:
            user += "\nYour last answer failed: " + hint[:400] + " Fix it."
        obj = self._chat(self.SYSTEM, user, 0.4, self.SCHEMA, max_tokens=1500)
        if isinstance(obj, dict) and isinstance(obj.get("puzzles"), list):
            return obj["puzzles"]
        if isinstance(obj, list):
            return obj
        raise BackendUnavailable("Local model response did not contain a puzzles list.")

    def generate_themes(self, brief, tries=3):
        hint, best, last = "", [], "Model endpoint did not return usable puzzles"
        self.dropped = []
        for _ in range(max(1, min(int(tries), 3))):
            try:
                themes = self._ask(brief, hint)
                errs, _ = validate_themes(themes)
            except Exception as e:
                hint = f"{type(e).__name__}: {str(e)[:160]}"
                last = f"Model endpoint did not return usable puzzles: {hint}"
                continue
            if errs:
                hint = "; ".join(errs[:3])
                last = "Model output failed validation: " + hint
                if isinstance(themes, list):
                    ok = [t for t in themes if isinstance(t, dict) and not validate_themes([t])[0]]
                    if len(ok) > len(best):
                        best = ok
                        self.dropped = [f"{t.get('title', 'untitled')!r}: failed format checks, dropped" for t in themes if t not in ok]
                continue
            for t in themes:
                t["origin"] = "model-generated, unreviewed"
            self.dropped = []
            return themes
        if best:
            for t in best:
                t["origin"] = "model-generated, unreviewed"
            return best
        raise BackendUnavailable(last)

    def check_theme_words(self, title, words):
        """Return one model verdict per word; the model call always uses temperature zero."""
        if not isinstance(title, str) or not isinstance(words, list) or not 1 <= len(words) <= 14:
            raise BackendUnavailable("Theme review needs one title and 1 to 14 words.")
        user = json.dumps({"theme": title[:100], "words": words}, ensure_ascii=False)
        obj = self._chat(self.REVIEW_SYSTEM, user, 0.0, self.REVIEW_SCHEMA, max_tokens=900)
        items = obj.get("words") if isinstance(obj, dict) else None
        if not isinstance(items, list):
            raise BackendUnavailable("Theme review response did not contain a words list.")
        expected = {w.casefold() for w in words}
        got = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            word = item.get("word")
            verdict = item.get("verdict")
            reason = item.get("reason", "")
            if not isinstance(word, str) or word.casefold() not in expected or verdict not in ("on_theme", "off_theme", "uncertain"):
                continue
            got[word.casefold()] = {"word": word, "verdict": verdict, "reason": str(reason)[:160]}
        return [got.get(w.casefold(), {"word": w, "verdict": "uncertain", "reason": "Model omitted this word; review it by hand."}) for w in words]

    def suggest_edit(self, kind, text):
        if not isinstance(text, str) or not text.strip() or len(text) > 3000:
            raise BackendUnavailable("Text to edit must contain 1 to 3000 characters.")
        user = json.dumps({"text_type": str(kind)[:50], "text": text}, ensure_ascii=False)
        obj = self._chat(self.EDIT_SYSTEM, user, 0.0, self.EDIT_SCHEMA, max_tokens=1000)
        suggestion = obj.get("suggestion") if isinstance(obj, dict) else None
        if not isinstance(suggestion, str) or not suggestion.strip() or len(suggestion) > 3000 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", suggestion):
            raise BackendUnavailable("Local model returned an empty or invalid edit suggestion.")
        return suggestion.strip()
