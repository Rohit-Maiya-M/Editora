"""Read and update the book's editable prose without applying suggestions implicitly."""
import json
import os
from . import storage

TEXT_KEYS = {"intro", "how_to_play", "description"}
DEFAULTS = {
    "intro": "Take your time and enjoy these large-print word searches. Each puzzle follows a simple theme, with answers at the back of the book.",
    "how_to_play": "Find every word in the list. Words run left to right, top to bottom, or diagonally down to the right. Circle each word when you find it. Letters can be shared between words.\n\nAnswers are at the back of the book.",
}


class EditError(ValueError):
    pass


class StaleText(EditError):
    pass


def _paths(root):
    return os.path.join(root, "metadata.json"), os.path.join(root, "data", "themes.json")


def _read(path, label):
    try:
        with open(path, encoding="utf-8") as f:
            value = json.load(f)
    except (OSError, ValueError) as e:
        raise EditError(f"Could not read {label}: {e}") from e
    if not isinstance(value, (dict, list)):
        raise EditError(f"{label} must contain valid structured data.")
    return value


def _note_index(key):
    if not isinstance(key, str) or not key.startswith("note:"):
        return None
    raw = key[5:]
    if not raw.isdigit() or len(raw) > 4:
        raise EditError("Choose a valid puzzle note.")
    return int(raw)


def labels(root):
    metadata_path, themes_path = _paths(root)
    metadata = _read(metadata_path, "metadata.json")
    themes = _read(themes_path, "data/themes.json")
    if not isinstance(metadata, dict) or not isinstance(themes, list):
        raise EditError("Book details or puzzle data have the wrong format.")
    choices = [("intro", "Introduction"), ("how_to_play", "How to play"), ("description", "Back-cover description")]
    for i, theme in enumerate(themes):
        if isinstance(theme, dict):
            choices.append((f"note:{i}", f"Puzzle note — {str(theme.get('title', f'Puzzle {i + 1}'))[:80]}"))
    return choices


def get_text(root, key):
    if key in TEXT_KEYS:
        meta = _read(os.path.join(root, "metadata.json"), "metadata.json")
        if not isinstance(meta, dict):
            raise EditError("metadata.json must be an object.")
        value = meta.get(key, DEFAULTS.get(key, ""))
        if not isinstance(value, str): raise EditError(f"{key} in metadata.json must be plain text.")
        return value
    index = _note_index(key)
    if index is None:
        raise EditError("Choose a valid book-text field.")
    themes = _read(os.path.join(root, "data", "themes.json"), "data/themes.json")
    if index >= len(themes) or not isinstance(themes[index], dict):
        raise EditError("That puzzle note no longer exists.")
    value = themes[index].get("note", "")
    if not isinstance(value, str): raise EditError("The puzzle note must be plain text.")
    return value


def validate_text(key, text):
    if not isinstance(text, str):
        raise EditError("Text must be plain text.")
    limit = 200 if key.startswith("note:") else (2000 if key == "description" else 1200)
    if len(text) > limit:
        raise EditError(f"Text is too long (limit {limit} characters).")
    if any((ord(c) < 32 and c not in "\n\t") or ord(c) == 127 for c in text):
        raise EditError("Text contains a control character; remove it and try again.")
    if not text.strip():
        raise EditError("Text must not be empty.")
    return text


def apply_text(root, key, expected_current, new_text):
    """Apply exactly one human-approved suggestion if the source has not changed."""
    validate_text(key, new_text)
    current = get_text(root, key)
    if current != expected_current:
        raise StaleText("This text changed after the suggestion was made. Reload the page and make a new suggestion.")
    metadata_path, themes_path = _paths(root)
    if key in TEXT_KEYS:
        metadata = _read(metadata_path, "metadata.json")
        if key == "intro" and len(new_text) > 1200:
            raise EditError("Introduction is limited to 1200 characters.")
        if key == "how_to_play" and len(new_text) > 1200:
            raise EditError("How-to-play text is limited to 1200 characters.")
        metadata[key] = new_text
        storage.atomic_write_json(root, metadata_path, metadata)
        return
    index = _note_index(key)
    if index is None:
        raise EditError("Choose a valid book-text field.")
    themes = _read(themes_path, "data/themes.json")
    if index >= len(themes) or not isinstance(themes[index], dict):
        raise EditError("That puzzle note no longer exists.")
    themes[index]["note"] = new_text
    storage.atomic_write_json(root, themes_path, themes)
