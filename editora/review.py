"""Human-facing word warnings: dictionary lookup plus local model theme review."""
from functools import lru_cache
import re


@lru_cache(maxsize=1)
def dictionary_words():
    """Load CMUdict once; no network access is performed."""
    try:
        import cmudict
    except ImportError as e:
        raise RuntimeError("Dictionary package is missing. Run: python -m pip install -r requirements.txt") from e
    return {w.casefold() for w in cmudict.words() if isinstance(w, str) and w.isascii()}


def is_dictionary_word(word, words=None):
    """Return whether a word is in CMUdict or a clear two-word compound in it."""
    if not isinstance(word, str) or not re.fullmatch(r"[A-Za-z]{3,11}", word):
        return False
    vocab = words if words is not None else dictionary_words()
    value = word.casefold()
    if value in vocab:
        return True
    # Some genuine closed compounds are absent from pronunciation dictionaries.
    # Accept only a split where both complete parts are themselves dictionary words.
    return any(value[:i] in vocab and value[i:] in vocab for i in range(3, len(value) - 2))


def review_puzzles(themes, model, word_check=is_dictionary_word):
    """Return detailed per-word statuses and warning counts without changing words.

    A model/network failure is represented as an unavailable warning; it never
    makes a word disappear or makes the puzzle appear approved.
    """
    results, warnings, model_errors = [], [], []
    try:
        vocab = dictionary_words()
        dictionary_available = True
    except RuntimeError as e:
        vocab = None
        dictionary_available = False
        dictionary_error = str(e)

    if not isinstance(themes, list):
        return {"dictionary": "unavailable" if not dictionary_available else "CMUdict", "model": getattr(model, "name", "local model"),
                "puzzles": [], "warnings": [], "model_errors": [],
                "dictionary_error": None if dictionary_available else dictionary_error}

    for theme in themes:
        if not isinstance(theme, dict):
            continue
        title, original_words = theme.get("title", "(untitled)"), theme.get("words", [])
        if not isinstance(original_words, list):
            continue
        valid_words = [w for w in original_words if isinstance(w, str)]
        try:
            verdicts = model.check_theme_words(title, valid_words)
            verdict_map = {v["word"].casefold(): v for v in verdicts if isinstance(v, dict) and isinstance(v.get("word"), str)}
            model_error = None
        except Exception as e:
            verdict_map = {}
            model_error = f"{type(e).__name__}: {str(e)[:180]}"
            model_errors.append({"title": title, "error": model_error})

        word_results = []
        for word in valid_words:
            if dictionary_available:
                try:
                    known = bool(word_check(word, vocab))
                except TypeError:
                    known = bool(word_check(word))
            else:
                known = None
            verdict = verdict_map.get(word.casefold())
            theme_status = verdict.get("verdict") if verdict else "unavailable"
            reason = verdict.get("reason", "") if verdict else ("Local model review failed; check this word by hand." if model_error else "Model omitted this word; check it by hand.")
            flags = []
            if known is False:
                flags.append("not found in dictionary")
            elif known is None:
                flags.append("dictionary check unavailable")
            if theme_status == "off_theme":
                flags.append("model says off-theme")
            elif theme_status in ("uncertain", "unavailable"):
                flags.append("theme needs human review")
            item = {"word": word, "dictionary_match": known, "theme_verdict": theme_status, "reason": reason[:160], "flags": flags}
            word_results.append(item)
            if flags:
                warnings.append({"title": title, **item})

        results.append({"title": title, "words": word_results})

    return {
        "dictionary": "CMUdict 1.1.3" if dictionary_available else "unavailable",
        "dictionary_error": None if dictionary_available else dictionary_error,
        "model": getattr(model, "name", model.__class__.__name__),
        "model_temperature": 0,
        "puzzles": results,
        "warnings": warnings,
        "warning_count": len(warnings),
        "dictionary_unknown_count": sum(w["dictionary_match"] is False for p in results for w in p["words"]),
        "off_theme_count": sum(w["theme_verdict"] == "off_theme" for p in results for w in p["words"]),
        "model_unavailable_count": sum(w["theme_verdict"] == "unavailable" for p in results for w in p["words"]),
        "model_errors": model_errors,
    }
