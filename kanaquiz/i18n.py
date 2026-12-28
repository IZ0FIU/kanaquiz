"""Minimal built-in translations (no external dependencies).

To add a language: add a dict to TRANSLATIONS with the same keys and
add its code to LANGUAGES.
"""

import os

LANGUAGES = ["it", "en"]

TRANSLATIONS = {
    "it": {
        "app_title": "KanaQuiz",
        "mode_direct": "🔁 Kana → Romaji",
        "mode_reverse": "🔁 Romaji → Kana",
        "script_hiragana": "あ Hiragana",
        "script_katakana": "ア Katakana",
        "script_misto": "🔀 Misto",
        "exam_on": "⏱ Esame: ON",
        "exam_off": "⏱ Esame: OFF",
        "table_btn": "🈁 Tabella caratteri",
        "save_quit_btn": "💾 Salva ed esci",
        "lang_btn": "🌐 IT",
        "stats": "Sessione: ✅{correct} ❌{wrong}{acc}  ·  Streak: 🔥{streak}",
        "correct": "✅ Corretto!",
        "wrong_era": "❌ Era '{answer}'",
        "timeout_era": "⏰ Tempo scaduto! Era '{answer}'",
        "no_chars": "Nessun carattere attivo!",
        "status_active": "Caratteri attivi: {n}  ·  Tasti: 1–6 rispondi · M modalità",
        "status_chars": "Caratteri attivi: {n}",
        "status_error": "⚠ Errore: {err} (dettagli in kanaquiz_error.log)",
        "suggest_title": "Nuovo gruppo",
        "suggest_body": (
            "Stai andando benissimo! ({correct}/{total}, {pct}%)\n\n"
            "Aggiungere il gruppo {group}?\n{chars}"
        ),
        "group_added": "Aggiunto gruppo {group}",
    },
    "en": {
        "app_title": "KanaQuiz",
        "mode_direct": "🔁 Kana → Romaji",
        "mode_reverse": "🔁 Romaji → Kana",
        "script_hiragana": "あ Hiragana",
        "script_katakana": "ア Katakana",
        "script_misto": "🔀 Mixed",
        "exam_on": "⏱ Exam: ON",
        "exam_off": "⏱ Exam: OFF",
        "table_btn": "🈁 Character table",
        "save_quit_btn": "💾 Save & quit",
        "lang_btn": "🌐 EN",
        "stats": "Session: ✅{correct} ❌{wrong}{acc}  ·  Streak: 🔥{streak}",
        "correct": "✅ Correct!",
        "wrong_era": "❌ It was '{answer}'",
        "timeout_era": "⏰ Time's up! It was '{answer}'",
        "no_chars": "No active characters!",
        "status_active": "Active characters: {n}  ·  Keys: 1–6 answer · M mode",
        "status_chars": "Active characters: {n}",
        "status_error": "⚠ Error: {err} (details in kanaquiz_error.log)",
        "suggest_title": "New group",
        "suggest_body": (
            "You're doing great! ({correct}/{total}, {pct}%)\n\n"
            "Add the {group} group?\n{chars}"
        ),
        "group_added": "Added group {group}",
    },
}


def detect_language():
    """Language from the environment (LANGUAGE / LC_ALL / LC_MESSAGES / LANG)."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if not val:
            continue
        code = val.split(":")[0].split(".")[0].split("_")[0].lower()
        if code in TRANSLATIONS:
            return code
        break
    return "en"


class Translator:
    def __init__(self, lang=None):
        self.lang = lang if lang in TRANSLATIONS else detect_language()

    def set_language(self, lang):
        if lang in TRANSLATIONS:
            self.lang = lang

    def next_language(self):
        i = LANGUAGES.index(self.lang)
        self.lang = LANGUAGES[(i + 1) % len(LANGUAGES)]
        return self.lang

    def __call__(self, key, **kwargs):
        text = TRANSLATIONS[self.lang].get(key) or TRANSLATIONS["en"][key]
        return text.format(**kwargs) if kwargs else text
