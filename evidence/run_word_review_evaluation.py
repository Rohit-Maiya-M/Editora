"""Run a small, explicitly human-labeled word-review check against localhost:8088.

Requires the optional local model server; performs no external calls and writes
its result to evidence/word_review_evaluation.json.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from editora import backends, review

CASES = [
    {
        "title": "Common Garden Songbirds",
        "words": ["ROBIN", "SPARROW", "BLUEJAY", "SHEEP", "RABBIT", "TURKEY", "PANDA", "WATERFALL", "OCTOPUS", "TURTLE", "DOLPHIN", "FLATULCEW"],
        "labels": {
            "ROBIN": ("on_theme", True, "Common garden songbird."),
            "SPARROW": ("on_theme", True, "Common garden songbird."),
            "BLUEJAY": ("on_theme", True, "Common garden songbird; closed compound."),
            "SHEEP": ("off_theme", True, "Mammal, not a songbird."),
            "RABBIT": ("off_theme", True, "Mammal, not a songbird."),
            "TURKEY": ("off_theme", True, "Not a common garden songbird."),
            "PANDA": ("off_theme", True, "Mammal, not a songbird."),
            "WATERFALL": ("off_theme", True, "Landform, not a bird."),
            "OCTOPUS": ("off_theme", True, "Marine animal, not a bird."),
            "TURTLE": ("off_theme", True, "Reptile, not a bird."),
            "DOLPHIN": ("off_theme", True, "Marine mammal, not a bird."),
            "FLATULCEW": ("not_scored_nonword", False, "Historical malformed output; not an English word."),
        },
    },
    {
        "title": "Cooking Utensils",
        "words": ["SPOON", "KNIFE", "PLATE", "BOWL", "WHISK", "PAN", "POT", "FORK", "BUTLER", "DECKLE", "LADDER", "HATCH", "GLASS", "INDIGENOUS"],
        "labels": {
            "SPOON": ("on_theme", True, "Common cooking/eating utensil."),
            "KNIFE": ("on_theme", True, "Common cooking utensil."),
            "PLATE": ("on_theme", True, "Common kitchen item."),
            "BOWL": ("on_theme", True, "Common kitchen item."),
            "WHISK": ("on_theme", True, "Common cooking utensil."),
            "PAN": ("on_theme", True, "Common cooking utensil."),
            "POT": ("on_theme", True, "Common cooking utensil."),
            "FORK": ("on_theme", True, "Common cooking/eating utensil."),
            "BUTLER": ("off_theme", True, "A person or job, not a utensil."),
            "DECKLE": ("off_theme", True, "A paper edge, not a kitchen utensil."),
            "LADDER": ("off_theme", True, "Not a kitchen utensil."),
            "HATCH": ("off_theme", True, "Not a kitchen utensil."),
            "GLASS": ("off_theme", True, "Generic material/object, not a cooking utensil."),
            "INDIGENOUS": ("off_theme", True, "An adjective, not a cooking utensil."),
        },
    },
]


def main():
    model = backends.OpenAICompatBackend("http://127.0.0.1:8088", "Qwen3-4B-Q4_K_M.gguf", timeout=300)
    themes = [{"title": c["title"], "words": c["words"]} for c in CASES]
    if any(len(theme["words"]) > 14 for theme in themes):
        raise SystemExit("Evaluation case exceeds the model review limit of 14 words per puzzle.")
    reviewed = review.review_puzzles(themes, model)
    if reviewed["model_errors"]:
        raise SystemExit("Local model review failed: " + json.dumps(reviewed["model_errors"]))
    word_rows = []
    for case, result in zip(CASES, reviewed["puzzles"]):
        for item in result["words"]:
            expected_theme, is_english_word, reason = case["labels"][item["word"]]
            word_rows.append({
                "theme": case["title"], "word": item["word"],
                "human_theme_label": expected_theme,
                "human_english_word": is_english_word,
                "human_reason": reason,
                "dictionary_match": item["dictionary_match"],
                "model_theme_verdict": item["theme_verdict"],
                "warning_flags": item["flags"],
                "model_reason": item["reason"],
            })

    dictionary_rows = [r for r in word_rows if isinstance(r["human_english_word"], bool)]
    dict_fp = [r["word"] for r in dictionary_rows if r["human_english_word"] and r["dictionary_match"] is False]
    dict_fn = [r["word"] for r in dictionary_rows if not r["human_english_word"] and r["dictionary_match"] is True]
    theme_rows = [r for r in word_rows if r["human_theme_label"] in ("on_theme", "off_theme")]
    theme_fp = [r["word"] for r in theme_rows if r["human_theme_label"] == "on_theme" and r["model_theme_verdict"] in ("off_theme", "uncertain")]
    theme_fn = [r["word"] for r in theme_rows if r["human_theme_label"] == "off_theme" and r["model_theme_verdict"] == "on_theme"]
    uncertain = [r["word"] for r in theme_rows if r["model_theme_verdict"] == "uncertain"]
    unavailable = [r["word"] for r in theme_rows if r["model_theme_verdict"] == "unavailable"]
    model_off = [r["word"] for r in theme_rows if r["model_theme_verdict"] == "off_theme"]
    model_scored = [r for r in theme_rows if r["model_theme_verdict"] in ("on_theme", "off_theme")]
    model_correct = sum(r["model_theme_verdict"] == r["human_theme_label"] for r in model_scored)

    out = {
        "title": "Small human-labeled word-review check",
        "purpose": "Check dictionary flags and per-word model theme judgments against historical CP10 failure examples and obvious positive examples.",
        "model": model.model,
        "endpoint": "http://127.0.0.1:8088 (loopback only)",
        "model_temperature": reviewed["model_temperature"],
        "dictionary": reviewed["dictionary"],
        "source_basis": "Historical failures and off-theme words are documented in evidence/e2e_clean_zip_run_2026-11-12.json. Human labels are the explicit labels embedded in this script, assigned from the named narrow themes; they are not independent expert annotations.",
        "limitations": [
            "This is a tiny curated sample (26 words), not a benchmark or an estimate of real-world error rates.",
            "Labels are subjective, especially for broad or borderline themes; only the words and reasons shown here were scored.",
            "The model was instructed to return per-word verdicts at temperature 0; that does not guarantee general correctness or determinism across runtimes.",
            "A model verdict of uncertain is a human-review warning, not counted as a false negative; unavailable results are reported separately.",
            "Dictionary omissions can flag valid names, variants, compounds, or less-common words. Dictionary presence does not establish puzzle relevance.",
        ],
        "summary": {
            "total_words": len(word_rows),
            "dictionary": {
                "scored_words": len(dictionary_rows), "flagged_valid_word_false_positives": dict_fp,
                "missed_nonword_false_negatives": dict_fn,
                "nonword_warning_flags": [r["word"] for r in dictionary_rows if not r["human_english_word"] and r["dictionary_match"] is False],
            },
            "theme_model": {
            "english_words": len(theme_rows), "available_binary_verdicts_scored": len(model_scored), "exact_verdict_matches": model_correct,
                "off_theme_verdicts": model_off, "false_positive_warnings_on_human_on_theme": theme_fp,
                "false_negative_misses_human_off_theme_but_model_on_theme": theme_fn,
                "uncertain_human_review_warnings": uncertain, "unavailable_verdicts": unavailable,
            },
            "warning_count_from_review": reviewed["warning_count"],
            "model_errors": reviewed["model_errors"],
        },
        "words": word_rows,
    }
    path = os.path.join(os.path.dirname(__file__), "word_review_evaluation.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(out["summary"], indent=2, ensure_ascii=False))
    print(f"Full results: {path}")


if __name__ == "__main__":
    main()
