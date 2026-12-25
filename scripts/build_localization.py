#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate Localizable.xcstrings, InfoPlist.xcstrings, and fastlane/metadata/ across 51 in-app / 50 ASC locales."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from i18n_locales_a_m import LOCALES_A_M  # noqa: E402
from i18n_locales_n_z import LOCALES_N_Z  # noqa: E402

SUPPORT_URL = "https://www.smolkin.org/support/"
MARKETING_URL = "https://smolkapps.com/"
PRIVACY_URL = "https://www.smolkin.org/legal/privacy/"

STRING_COMMENTS: dict[str, str] = {
    "Decide For Me": "Navigation bar title",
    "Deciding…": "Status label shown while spinning options",
    "Result": "Header label above the chosen option",
    "No result yet": "Accessibility value before any decision is made",
    "Decide": "Primary button to pick a random option",
    "Options": "Section heading for candidate options",
    "Clear": "Destructive button to clear options or history",
    "Add an option…": "Placeholder in the option text field",
    "Add Option": "Accessibility label for button that adds the typed option",
    "Remove %@": "Accessibility label for removing a specific option",
    "No options yet. Add some, or tap a preset above.": "Empty state text when no options are present",
    "History": "Section heading for recent decisions",
    "Yes / No": "Preset chip title for Yes or No choice",
    "Coin Flip": "Preset chip title for flipping a coin",
    "Rock · Paper · Scissors": "Preset chip title for Rock Paper Scissors",
    "Roll a D6": "Preset chip title for rolling a 6-sided die",
    "Yes": "Affirmative option in Yes/No preset",
    "No": "Negative option in Yes/No preset",
    "Heads": "Heads side of a coin flip",
    "Tails": "Tails side of a coin flip",
    "Rock": "Rock choice in Rock Paper Scissors",
    "Paper": "Paper choice in Rock Paper Scissors",
    "Scissors": "Scissors choice in Rock Paper Scissors",
    "Scheduled Maintenance": "Title shown when the app is temporarily in maintenance mode",
    "Decide For Me is undergoing scheduled maintenance.": "Message shown when the app is undergoing scheduled maintenance",
    "Update Required": "Title for mandatory app update screen",
    "This version of Decide For Me is no longer supported. Please update to continue.": "Message shown when a specific installed app version has been blocked",
    "A newer version of Decide For Me is required to continue.": "Message shown when installed version is older than minimum supported version",
    "New Version Available": "Title for optional app update alert",
    "A newer version of Decide For Me (%@) is available.": "Soft update prompt message with latest version number placeholder",
    "Update Now": "Button title to open the App Store and update immediately",
    "Update": "Button in optional update alert to open App Store",
    "Not Now": "Cancel button in optional update alert",
}

PLURAL_COMMENTS: dict[str, str] = {
    "%lld options": "Pluralized accessibility count of current options",
    "%lld decisions": "Pluralized accessibility count of recorded decisions",
}

POLICY_SUMMARY = {
    "app_id": "6785593979",
    "bundle_id": "org.smolkin.DecideForMe",
    "data_collection": "none",
    "accounts_required": False,
    "ads": False,
    "in_app_purchases": False,
    "subscriptions": False,
    "external_ai": False,
    "network_calls": [
        "GET https://smolkapps.com/api/versions/decide-for-me.json (anonymous static startup version-enforcement JSON)"
    ],
    "privacy_url": PRIVACY_URL,
    "support_url": SUPPORT_URL,
    "marketing_url": MARKETING_URL,
}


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


def main() -> int:
    all_locales: dict[str, dict] = {}
    all_locales.update(LOCALES_A_M)
    all_locales.update(LOCALES_N_Z)

    if len(all_locales) != 51:
        raise AssertionError(f"Expected 51 in-app locales, got {len(all_locales)}")

    expected_keys = set(STRING_COMMENTS.keys())
    expected_plurals = set(PLURAL_COMMENTS.keys())

    # Build Localizable.xcstrings
    loc_strings: dict[str, dict] = {}
    for key in sorted(expected_keys):
        localizations: dict[str, dict] = {}
        for lang in sorted(all_locales.keys()):
            val = all_locales[lang]["strings"][key]
            localizations[lang] = {
                "stringUnit": {
                    "state": "translated",
                    "value": val,
                }
            }
        loc_strings[key] = {
            "comment": STRING_COMMENTS[key],
            "extractionState": "manual",
            "localizations": localizations,
        }

    for pkey in sorted(expected_plurals):
        localizations = {}
        for lang in sorted(all_locales.keys()):
            forms = all_locales[lang]["plurals"][pkey]
            plural_map = {
                form: {"stringUnit": {"state": "translated", "value": text}}
                for form, text in forms.items()
            }
            localizations[lang] = {
                "variations": {
                    "plural": plural_map,
                }
            }
        loc_strings[pkey] = {
            "comment": PLURAL_COMMENTS[pkey],
            "extractionState": "manual",
            "localizations": localizations,
        }

    localizable_catalog = {
        "sourceLanguage": "en",
        "strings": loc_strings,
        "version": "1.0",
    }

    # Build InfoPlist.xcstrings
    info_strings: dict[str, dict] = {}
    for ikey, comment in (
        ("CFBundleDisplayName", "Localized home-screen app icon title"),
        ("CFBundleName", "Localized short bundle name"),
    ):
        localizations = {}
        for lang in sorted(all_locales.keys()):
            dname = all_locales[lang]["display_name"]
            localizations[lang] = {
                "stringUnit": {
                    "state": "translated",
                    "value": dname,
                }
            }
        info_strings[ikey] = {
            "comment": comment,
            "extractionState": "manual",
            "localizations": localizations,
        }

    infoplist_catalog = {
        "sourceLanguage": "en",
        "strings": info_strings,
        "version": "1.0",
    }

    (ROOT / "DecideForMe" / "Localizable.xcstrings").write_text(
        json.dumps(localizable_catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (ROOT / "DecideForMe" / "InfoPlist.xcstrings").write_text(
        json.dumps(infoplist_catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Build fastlane/metadata/<asc_locale>/ + policy_revision.json
    meta_root = ROOT / "fastlane" / "metadata"
    meta_root.mkdir(parents=True, exist_ok=True)

    canonical_policy_bytes = json.dumps(
        POLICY_SUMMARY, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    en_desc = all_locales["en"]["store"]["description"].strip()
    policy_hash = hashlib.sha256(
        canonical_policy_bytes + b"\n" + en_desc.encode("utf-8")
    ).hexdigest()

    locale_stamps: dict[str, dict] = {}
    errors: list[str] = []

    for lang in sorted(all_locales.keys()):
        asc_code = all_locales[lang]["asc"]
        store = all_locales[lang]["store"]
        if asc_code is None:
            continue
        assert store is not None, f"Missing store block for {asc_code}"

        ldir = meta_root / asc_code
        ldir.mkdir(parents=True, exist_ok=True)

        name = store["name"].strip()
        subtitle = store["subtitle"].strip()
        promo = store["promo"].strip()
        keywords = store["keywords"].strip()
        description = store["description"].strip()

        if len(name) > 30:
            errors.append(f"{asc_code} name > 30 ({len(name)}): {name}")
        if len(subtitle) > 30:
            errors.append(f"{asc_code} subtitle > 30 ({len(subtitle)}): {subtitle}")
        if len(promo) > 170:
            errors.append(f"{asc_code} promo > 170 ({len(promo)})")
        if len(keywords) > 100:
            errors.append(f"{asc_code} keywords > 100 ({len(keywords)}): {keywords}")
        if len(description) > 4000:
            errors.append(f"{asc_code} description > 4000 ({len(description)})")

        # Check keyword collisions against name + subtitle words
        title_words = tokenize_words(name) | tokenize_words(subtitle)
        kw_tokens = keywords.split(",")
        seen_kw: set[str] = set()
        for tok in kw_tokens:
            if not tok or tok != tok.strip():
                errors.append(f"{asc_code} invalid keyword spacing/empty: {tok!r}")
            cf = tok.casefold()
            if cf in seen_kw:
                errors.append(f"{asc_code} duplicate keyword: {tok!r}")
            seen_kw.add(cf)
            tok_words = tokenize_words(tok)
            if len(tok_words) == 1 and (tok_words & title_words):
                errors.append(
                    f"{asc_code} keyword {tok!r} duplicates word in name/subtitle ({name} / {subtitle})"
                )

        (ldir / "name.txt").write_text(name + "\n", encoding="utf-8")
        (ldir / "subtitle.txt").write_text(subtitle + "\n", encoding="utf-8")
        (ldir / "promotional_text.txt").write_text(promo + "\n", encoding="utf-8")
        (ldir / "keywords.txt").write_text(keywords + "\n", encoding="utf-8")
        (ldir / "description.txt").write_text(description + "\n", encoding="utf-8")
        (ldir / "support_url.txt").write_text(SUPPORT_URL + "\n", encoding="utf-8")
        (ldir / "marketing_url.txt").write_text(MARKETING_URL + "\n", encoding="utf-8")
        (ldir / "privacy_url.txt").write_text(PRIVACY_URL + "\n", encoding="utf-8")

        locale_stamps[asc_code] = {
            "in_app_locale": lang,
            "policy_revision": policy_hash,
            "description_sha256": hashlib.sha256(description.encode("utf-8")).hexdigest(),
            "privacy_url": PRIVACY_URL,
            "support_url": SUPPORT_URL,
            "marketing_url": MARKETING_URL,
        }

    policy_doc = {
        "schema_version": 1,
        "updated_at": "2026-12-25",
        "source_locale": "en-US",
        "policy_revision": policy_hash,
        "policy_summary": POLICY_SUMMARY,
        "locales": dict(sorted(locale_stamps.items())),
    }
    (meta_root / "policy_revision.json").write_text(
        json.dumps(policy_doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if errors:
        print("VALIDATION ERRORS:")
        for err in errors:
            print("  -", err)
        return 1

    print(
        f"Generated 51 in-app locales (Localizable.xcstrings: {len(loc_strings)} keys, "
        f"InfoPlist.xcstrings: {len(info_strings)} keys) and {len(locale_stamps)} ASC metadata locales."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
