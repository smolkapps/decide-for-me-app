#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Automated verification gate for Decide For Me 4-layer localization (51 in-app + 50 ASC locales)."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALIZABLE_PATH = ROOT / "DecideForMe" / "Localizable.xcstrings"
INFOPLIST_PATH = ROOT / "DecideForMe" / "InfoPlist.xcstrings"
PBXPROJ_PATH = ROOT / "DecideForMe.xcodeproj" / "project.pbxproj"
METADATA_ROOT = ROOT / "fastlane" / "metadata"
POLICY_REVISION_PATH = METADATA_ROOT / "policy_revision.json"

EXPECTED_IN_APP_LOCALES = {
    "ar", "bn", "ca", "cs", "da", "de", "el", "en", "en-AU", "en-CA",
    "en-GB", "es", "es-MX", "fi", "fr", "fr-CA", "gu", "he", "hi", "hr",
    "hu", "id", "it", "ja", "kn", "ko", "ml", "mr", "ms", "my",
    "nb", "nl", "or", "pa", "pl", "pt-BR", "pt-PT", "ro", "ru", "sk",
    "sl", "sv", "ta", "te", "th", "tr", "uk", "ur", "vi", "zh-Hans",
    "zh-Hant",
}

EXPECTED_ASC_LOCALES = {
    "ar-SA", "bn-BD", "ca", "cs", "da", "de-DE", "el", "en-AU", "en-CA", "en-GB",
    "en-US", "es-ES", "es-MX", "fi", "fr-CA", "fr-FR", "gu-IN", "he", "hi", "hr",
    "hu", "id", "it", "ja", "kn-IN", "ko", "ml-IN", "mr-IN", "ms", "nl-NL",
    "no", "or-IN", "pa-IN", "pl", "pt-BR", "pt-PT", "ro", "ru", "sk", "sl-SI",
    "sv", "ta-IN", "te-IN", "th", "tr", "uk", "ur-PK", "vi", "zh-Hans", "zh-Hant",
}

ASC_TO_IN_APP = {
    "ar-SA": "ar", "bn-BD": "bn", "ca": "ca", "cs": "cs", "da": "da",
    "de-DE": "de", "el": "el", "en-AU": "en-AU", "en-CA": "en-CA", "en-GB": "en-GB",
    "en-US": "en", "es-ES": "es", "es-MX": "es-MX", "fi": "fi", "fr-CA": "fr-CA",
    "fr-FR": "fr", "gu-IN": "gu", "he": "he", "hi": "hi", "hr": "hr",
    "hu": "hu", "id": "id", "it": "it", "ja": "ja", "kn-IN": "kn",
    "ko": "ko", "ml-IN": "ml", "mr-IN": "mr", "ms": "ms", "nl-NL": "nl",
    "no": "nb", "or-IN": "or", "pa-IN": "pa", "pl": "pl", "pt-BR": "pt-BR",
    "pt-PT": "pt-PT", "ro": "ro", "ru": "ru", "sk": "sk", "sl-SI": "sl",
    "sv": "sv", "ta-IN": "ta", "te-IN": "te", "th": "th", "tr": "tr",
    "uk": "uk", "ur-PK": "ur", "vi": "vi", "zh-Hans": "zh-Hans", "zh-Hant": "zh-Hant",
}

RTL_LOCALES = {"ar", "he", "ur"}

EXPECTED_PLURAL_CATEGORIES: dict[str, set[str]] = {
    "ar": {"zero", "one", "two", "few", "many", "other"},
    "he": {"one", "two", "many", "other"},
    "sl": {"one", "two", "few", "other"},
    "cs": {"one", "few", "many", "other"},
    "sk": {"one", "few", "many", "other"},
    "pl": {"one", "few", "many", "other"},
    "ru": {"one", "few", "many", "other"},
    "uk": {"one", "few", "many", "other"},
    "hr": {"one", "few", "other"},
    "ro": {"one", "few", "other"},
    "id": {"other"},
    "ja": {"other"},
    "ko": {"other"},
    "ms": {"other"},
    "my": {"other"},
    "th": {"other"},
    "tr": {"other"},
    "vi": {"other"},
    "zh-Hans": {"other"},
    "zh-Hant": {"other"},
}

BANNED_TRADEMARKS = {
    "apple", "siri", "google", "openai", "chatgpt", "claude", "anthropic",
    "tiktok", "instagram", "facebook", "youtube", "dropbox", "onedrive",
    "adobe", "camscanner", "revenuecat", "tiny decisions", "wheel of names",
}

BANNED_AI_TELLS = [
    "delve", "supercharge", "unleash", "elevate", "realm", "seamless",
    "game-changer", "game changer", "revolutionize", "empower",
    "potenciar", "sumergirse", "plonger dans", "eintauchen",
    "深入探索", "赋能", "賦能", "深掘り", "새로운 차원의", "погрузиться в мир",
]

PLACEHOLDER_RE = re.compile(r"%(?:\d+\$)?(?:lld|ld|d|@|f)")


def tokenize_words(text: str) -> set[str]:
    words: set[str] = set()
    buf: list[str] = []
    for ch in text:
        if unicodedata.category(ch)[0] in ("L", "N", "M") or ch in ("\u200c", "\u200d"):
            buf.append(ch)
        else:
            if buf:
                words.add("".join(buf).casefold())
                buf.clear()
    if buf:
        words.add("".join(buf).casefold())
    return words


class TestLocalizationCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.localizable = json.loads(LOCALIZABLE_PATH.read_text(encoding="utf-8"))
        cls.infoplist = json.loads(INFOPLIST_PATH.read_text(encoding="utf-8"))
        cls.pbxproj = PBXPROJ_PATH.read_text(encoding="utf-8")
        cls.policy = json.loads(POLICY_REVISION_PATH.read_text(encoding="utf-8"))

    def test_locale_counts_and_known_regions_parity(self) -> None:
        self.assertEqual(len(EXPECTED_IN_APP_LOCALES), 51)
        self.assertEqual(len(EXPECTED_ASC_LOCALES), 50)

        match = re.search(r"knownRegions\s*=\s*\((.*?)\);", self.pbxproj, flags=re.DOTALL)
        self.assertIsNotNone(match, "knownRegions block missing from project.pbxproj")
        raw_regions = {
            token.strip().strip('"')
            for token in match.group(1).split(",")
            if token.strip()
        }
        self.assertIn("Base", raw_regions)
        self.assertEqual(raw_regions - {"Base"}, EXPECTED_IN_APP_LOCALES)

    def test_all_swift_localized_keys_present_in_catalog(self) -> None:
        swift_keys: set[str] = set()
        patterns = [
            re.compile(r'String\(\s*localized:\s*"([^"]+)"'),
            re.compile(r'Text\(\s*"([^"]+)"'),
            re.compile(r'Button\(\s*"([^"]+)"'),
            re.compile(r'TextField\(\s*"([^"]+)"'),
            re.compile(r'\.navigationTitle\(\s*"([^"]+)"'),
        ]
        for swift_file in (ROOT / "DecideForMe").glob("*.swift"):
            src = swift_file.read_text(encoding="utf-8")
            for pat in patterns:
                for m in pat.finditer(src):
                    swift_keys.add(m.group(1))

        catalog_keys = set(self.localizable["strings"].keys())
        missing = swift_keys - catalog_keys
        self.assertFalse(missing, f"Swift keys missing from Localizable.xcstrings: {missing}")

    def test_localizable_xcstrings_51_locale_key_and_placeholder_parity(self) -> None:
        strings = self.localizable["strings"]
        self.assertGreaterEqual(len(strings), 35)

        for key, entry in strings.items():
            locs = entry.get("localizations", {})
            self.assertEqual(
                set(locs.keys()),
                EXPECTED_IN_APP_LOCALES,
                f"Locale set mismatch on Localizable key {key!r}",
            )
            en_placeholders = PLACEHOLDER_RE.findall(key)

            if "variations" in locs["en"]:
                for lang, lobj in locs.items():
                    plural = lobj.get("variations", {}).get("plural", {})
                    expected_forms = EXPECTED_PLURAL_CATEGORIES.get(lang, {"one", "other"})
                    self.assertEqual(
                        set(plural.keys()),
                        expected_forms,
                        f"CLDR plural category mismatch for {lang} on {key!r}",
                    )
                    for form, unit in plural.items():
                        su = unit["stringUnit"]
                        self.assertEqual(su["state"], "translated")
                        val = su["value"].strip()
                        self.assertTrue(val, f"Empty plural value for {lang}/{form} on {key!r}")
                        if form == "other" and not (lang == "ar" and "%lld" not in val):
                            self.assertIn("%lld", val, f"Missing %lld in {lang}/other on {key!r}")
            else:
                for lang, lobj in locs.items():
                    su = lobj["stringUnit"]
                    self.assertEqual(su["state"], "translated")
                    val = su["value"].strip()
                    self.assertTrue(val, f"Empty translation for {lang} on {key!r}")
                    self.assertEqual(
                        PLACEHOLDER_RE.findall(val),
                        en_placeholders,
                        f"Placeholder mismatch for {lang} on {key!r}: {val!r}",
                    )
                    if "%@" in en_placeholders and lang in RTL_LOCALES:
                        self.assertIn(
                            "\u2068%@\u2069",
                            val,
                            f"RTL locale {lang} missing Bidi isolate around %@ in {key!r}: {val!r}",
                        )

    def test_regional_idioms_and_registers(self) -> None:
        strings = self.localizable["strings"]
        # Taiwan/HK Traditional Chinese vs Mainland Simplified Chinese
        self.assertNotEqual(
            strings["Coin Flip"]["localizations"]["zh-Hans"]["stringUnit"]["value"],
            strings["Coin Flip"]["localizations"]["zh-Hant"]["stringUnit"]["value"],
        )
        self.assertIn("軟體", strings["This version of Decide For Me is no longer supported. Please update to continue."]["localizations"]["zh-Hant"]["stringUnit"]["value"])
        self.assertIn("软件", strings["This version of Decide For Me is no longer supported. Please update to continue."]["localizations"]["zh-Hans"]["stringUnit"]["value"])
        # Mexican Spanish vs Spain Spanish
        self.assertEqual(strings["Heads"]["localizations"]["es-MX"]["stringUnit"]["value"], "Águila")
        self.assertEqual(strings["Heads"]["localizations"]["es"]["stringUnit"]["value"], "Cara")
        # Canadian French vs France French
        self.assertEqual(strings["Rock"]["localizations"]["fr-CA"]["stringUnit"]["value"], "Roche")
        self.assertEqual(strings["Rock"]["localizations"]["fr"]["stringUnit"]["value"], "Pierre")
        # Japanese です・ます and Korean 해요체
        self.assertTrue(
            strings["Decide For Me is undergoing scheduled maintenance."]["localizations"]["ja"]["stringUnit"]["value"].endswith("です。")
        )
        self.assertTrue(
            strings["Decide For Me is undergoing scheduled maintenance."]["localizations"]["ko"]["stringUnit"]["value"].endswith("요.")
        )

    def test_infoplist_xcstrings_51_locales_and_budgets(self) -> None:
        strings = self.infoplist["strings"]
        for req_key in ("CFBundleDisplayName", "CFBundleName"):
            self.assertIn(req_key, strings)
            locs = strings[req_key]["localizations"]
            self.assertEqual(set(locs.keys()), EXPECTED_IN_APP_LOCALES)
            for lang, lobj in locs.items():
                val = lobj["stringUnit"]["value"].strip()
                self.assertTrue(val)
                self.assertLessEqual(len(val), 30, f"{lang} {req_key} > 30 chars: {val!r}")

    def test_xcstringstool_compiles_both_catalogs(self) -> None:
        for catalog in (LOCALIZABLE_PATH, INFOPLIST_PATH):
            with tempfile.TemporaryDirectory() as td:
                res = subprocess.run(
                    ["xcrun", "xcstringstool", "compile", str(catalog), "--output-directory", td],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, f"xcstringstool failed on {catalog}: {res.stderr}")
                compiled_lprojs = {
                    p.name[:-len(".lproj")]
                    for p in Path(td).iterdir()
                    if p.name.endswith(".lproj")
                }
                self.assertEqual(compiled_lprojs, EXPECTED_IN_APP_LOCALES)

    def test_asc_50_locales_char_budgets_keywords_and_policy_revision(self) -> None:
        actual_dirs = {
            p.name
            for p in METADATA_ROOT.iterdir()
            if p.is_dir() and p.name != "review_information"
        }
        self.assertEqual(actual_dirs, EXPECTED_ASC_LOCALES)

        policy_locales = self.policy["locales"]
        self.assertEqual(set(policy_locales.keys()), EXPECTED_ASC_LOCALES)

        canonical_policy = json.dumps(
            self.policy["policy_summary"], sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        en_desc = (METADATA_ROOT / "en-US" / "description.txt").read_text(encoding="utf-8").strip()
        expected_hash = hashlib.sha256(
            canonical_policy + b"\n" + en_desc.encode("utf-8")
        ).hexdigest()
        self.assertEqual(self.policy["policy_revision"], expected_hash)

        for asc_locale in sorted(EXPECTED_ASC_LOCALES):
            ldir = METADATA_ROOT / asc_locale
            name = (ldir / "name.txt").read_text(encoding="utf-8").strip()
            subtitle = (ldir / "subtitle.txt").read_text(encoding="utf-8").strip()
            promo = (ldir / "promotional_text.txt").read_text(encoding="utf-8").strip()
            keywords = (ldir / "keywords.txt").read_text(encoding="utf-8").strip()
            desc = (ldir / "description.txt").read_text(encoding="utf-8").strip()
            sup = (ldir / "support_url.txt").read_text(encoding="utf-8").strip()
            mkt = (ldir / "marketing_url.txt").read_text(encoding="utf-8").strip()
            priv = (ldir / "privacy_url.txt").read_text(encoding="utf-8").strip()

            # Strict Unicode code-point budgets via len()
            self.assertTrue(1 <= len(name) <= 30, f"{asc_locale} name len={len(name)}")
            self.assertTrue(1 <= len(subtitle) <= 30, f"{asc_locale} subtitle len={len(subtitle)}")
            self.assertTrue(1 <= len(promo) <= 170, f"{asc_locale} promo len={len(promo)}")
            self.assertTrue(1 <= len(keywords) <= 100, f"{asc_locale} keywords len={len(keywords)}")
            self.assertTrue(80 <= len(desc) <= 4000, f"{asc_locale} desc len={len(desc)}")
            self.assertFalse((ldir / "release_notes.txt").exists(), f"{asc_locale} must omit release_notes.txt on v1.0")

            # Keyword hygiene: no space after commas, no dupes, no trademarks, no title/subtitle duplicates
            self.assertNotIn(", ", keywords, f"{asc_locale} keywords has space after comma")
            tokens = keywords.split(",")
            self.assertTrue(all(t and t == t.strip() for t in tokens), f"{asc_locale} bad keyword tokens")
            folded = [t.casefold() for t in tokens]
            self.assertEqual(len(folded), len(set(folded)), f"{asc_locale} duplicate keywords: {keywords}")

            title_words = tokenize_words(name) | tokenize_words(subtitle)
            for tok in tokens:
                self.assertNotIn(tok.casefold(), BANNED_TRADEMARKS, f"{asc_locale} trademark in keywords: {tok}")
                tw = tokenize_words(tok)
                if len(tw) == 1:
                    self.assertFalse(
                        tw & title_words,
                        f"{asc_locale} keyword {tok!r} repeats word from name/subtitle",
                    )

            # Plain text + • bullets, zero Markdown/HTML, zero AI-tells, UI terminology match
            self.assertIn("•", desc, f"{asc_locale} description missing • bullets")
            for bad_md in ("**", "##", "```", "<html", "<p>", "<br"):
                self.assertNotIn(bad_md, desc.lower(), f"{asc_locale} raw markup {bad_md!r} in description")
            for tell in BANNED_AI_TELLS:
                self.assertNotIn(tell, desc.casefold(), f"{asc_locale} banned AI-tell {tell!r} in description")
                self.assertNotIn(tell, promo.casefold(), f"{asc_locale} banned AI-tell {tell!r} in promo")

            in_app_lang = ASC_TO_IN_APP[asc_locale]
            ui_decide = self.localizable["strings"]["Decide"]["localizations"][in_app_lang]["stringUnit"]["value"]
            self.assertIn(
                ui_decide,
                desc,
                f"{asc_locale} description does not cite exact localized UI button {ui_decide!r}",
            )

            # URLs & policy_revision sync
            self.assertTrue(sup.startswith("https://"))
            self.assertTrue(mkt.startswith("https://"))
            self.assertTrue(priv.startswith("https://"))
            stamp = policy_locales[asc_locale]
            self.assertEqual(stamp["policy_revision"], expected_hash)
            self.assertEqual(
                stamp["description_sha256"],
                hashlib.sha256(desc.encode("utf-8")).hexdigest(),
            )


if __name__ == "__main__":
    unittest.main()
