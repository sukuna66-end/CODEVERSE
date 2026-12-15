"""Localization: all player-facing text lives in locales/*.json and content files."""
import json
import os


class Localizer:
    def __init__(self, locales_dir, default="en"):
        self.dir = locales_dir
        self.default = default
        self.lang = default
        self._cache = {}

    def available(self):
        return sorted(f[:-5] for f in os.listdir(self.dir) if f.endswith(".json"))

    def _load(self, lang):
        if lang not in self._cache:
            with open(os.path.join(self.dir, lang + ".json"), encoding="utf-8") as f:
                self._cache[lang] = json.load(f)
        return self._cache[lang]

    def set_language(self, lang):
        self._load(lang)
        self.lang = lang

    @property
    def rtl(self):
        return bool(self._load(self.lang).get("_meta", {}).get("rtl", False))

    def t(self, key, **kwargs):
        for lang in (self.lang, self.default):
            value = self._load(lang).get(key)
            if value is not None:
                return value.format(**kwargs) if kwargs else value
        return key

    def pick(self, field):
        """Resolve a content field of the form {"en": ..., "fa": ...}."""
        if isinstance(field, dict):
            return field.get(self.lang) or field.get(self.default) or ""
        return field
