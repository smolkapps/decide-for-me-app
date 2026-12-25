# Worklog

## 2026-12-25 — Full 4-layer global localization (51 in-app locales + 50 App Store Connect locales)

- **Goal:** Execute full 4-layer localization for `Decide For Me: Coin Flip` (`org.smolkin.DecideForMe`, ASC App ID `6785593979`, editable `v1.0 PREPARE_FOR_SUBMISSION`) per `MODULAR-APP-LOCALIZATION-PLAYBOOK.md`, `LLM_UI_SMELLS.md`, and `APP-USER-TESTING-GUIDE.md`.
- **Layer 1 & Layer 2 (SwiftUI + Presets + Plurals + VersionEnforcer + InfoPlist across 51 locales):**
  - Audited all 5 Swift files (`DecideForMeApp.swift`, `ContentView.swift`, `Decider.swift`, `DeciderViewModel.swift`, `Haptics.swift`).
  - Fixed ternary `Text(cond ? "A" : "B")` String-inference traps on `"Deciding…"` / `"Result"` and `"Decide"`, localized all `DecisionPreset` titles and preset option values (`Yes`/`No`, culturally native `Heads`/`Tails` coin sides, and `Rock`/`Paper`/`Scissors` across all 51 languages), and updated `DeciderViewModel.init` default options to `DecisionPreset.yesNo.options` so first launch preloads localized options instead of hardcoded English.
  - Hardened `VersionEnforcer` (`DecideForMeApp.swift`) with POSIX locale case-folding for `-uitesting`, optional per-locale `VersionPolicy.i18n` overrides (`nb` <-> `no` aware), and automatic fallback to compiled `Localizable.xcstrings` copy when non-English locales encounter boilerplate default English strings from `decide-for-me.json`. Added unit coverage in `DecideForMeTests/DeciderTests.swift`.
  - Added localized VoiceOver accessibility labels/values, CLDR `variations.plural` counts (`"%lld options"`, `"%lld decisions"` covering 6-form Arabic, 4-form Slavic/Slovenian/Hebrew, 3-form Croatian/Romanian, 1-form CJK/SE Asian/Turkish, and 2-form European/Indic), Unicode Bidi isolates (`\u{2068}%@\u{2069}`) around `%@` tokens in RTL locales (`ar`, `he`, `ur`), and adaptive vertical/horizontal sizing for +35% expansion (`de`, `ru`, `el`, `fi`, `ta`, `ml`) and tall scripts (`my`, `th`, Indic, `ur`, `vi`).
  - Generated `DecideForMe/Localizable.xcstrings` (35 keys × 51 locales) and `DecideForMe/InfoPlist.xcstrings` (`CFBundleDisplayName` + `CFBundleName` × 51 locales; no unused `NS*UsageDescription` keys added because the app requests zero OS permissions), and synced `DecideForMe.xcodeproj/project.pbxproj` `knownRegions` + `INFOPLIST_KEY_CFBundleDisplayName` for all 51 locales (all 50 Apple ASC languages + Burmese `my`).
- **Layer 3 (50 Official App Store Connect Metadata Locales):**
  - Generated `fastlane/metadata/<locale>/` (`name.txt`, `subtitle.txt`, `promotional_text.txt`, `keywords.txt`, `description.txt`, `support_url.txt`, `marketing_url.txt`, `privacy_url.txt`) across all 50 ASC locales plus `fastlane/metadata/policy_revision.json` (`v1.0` omits `release_notes.txt` / `whatsNew`).
  - Verified live HTTP 200 URLs (`https://www.smolkin.org/support/`, `https://smolkapps.com/`, `https://www.smolkin.org/legal/privacy/`).
  - Pushed all 50 locales live to ASC App `6785593979` (`v1.0` version `b34d80ad-9ef5-431a-aad2-7d675a099b9c`, editable `appInfo` `a6de6921-1dae-4e01-b85c-0436c01ebd07`) via `asc_push_locale.py`. Read back 50/50 `appStoreVersionLocalizations` and 50/50 `appInfoLocalizations` with zero incomplete fields; version remains `PREPARE_FOR_SUBMISSION` (not submitted for App Review).
- **Layer 4 (Web Landing):**
  - Audited repository tree; no web landing or marketing HTML exists in this repo (N/A).
- **Verification:**
  - Added `tests/test_localization_catalog.py` (7 automated checks covering 51/50 locale sets, Swift-to-catalog key parity, placeholder/CLDR plural/Bidi-isolate parity, regional idioms/registers, `xcstringstool compile`, ASC Unicode character budgets, keyword hygiene, UI-to-store button terminology match, and `policy_revision.json` SHA-256 sync) and wired it into `.github/workflows/studio-unsigned-ios-check.yml`.

## 2026-10-16 — Studio CI migration

Goal: preserve the paused release pipeline while moving future compute to the local Studio. Changed runner routing and hosted-image Xcode selection only; original signing/upload steps and triggers remain. The workflow remains disabled. YAML parsing passed; no signing, store upload or release was executed or credited as verified. Repository STUDIO_CI profile variables retain the original hosted label for rollback. Local release credentials and app-specific signing must be verified at an authorized future build.

## 2026-10-16 — Manual unsigned native Studio check

Add a separate manual check preserving the existing TestFlight workflow's Xcode selection and complete unit-test step for `DecideForMe.xcodeproj` / scheme `DecideForMe`. The shared scheme includes `DecideForMeTests`, whose 21 current XCTest methods target the actual `Decider` implementation. Preserve the existing iPhone 17 simulator destination and all test assertions; no new harness or selected-test filter is added.

After that existing gate, compile Release for generic iOS with the established unsigned Scanner flags: signing allowed/required NO and empty signing identity/entitlements. No extra dependency commands are needed because this project has no remote Swift package references. The existing Studio/hosted rollback profile is retained. The existing test command requires an available iPhone 17 simulator for the CI account.

The TestFlight workflow remains disabled and unchanged. Application source, tests, version and iOS17 deployment target are unchanged; no signing, archive, export, Fastlane or upload steps are included. YAML/structural/Bash syntax and trailing-whitespace checks pass. No native build or test was run during preparation, so no execution or runtime acceptance is claimed.

Root verification confirms available iPhone17 simulators under CIUID503 on installed26.2/27.0. The new workflow runs the same xcodebuild unit-test invocation once, without xcpretty or the old formatter/failure fallback: xcpretty is unavailable in the CI tool path. No test assertion or selected-test filter changes. Native Xcode output retains the actual failure status.

## 2026-10-17 — Studio native verification passed

Current-source run38991586307/a02e30a completedSUCCESS on the Studio. All21 existing DeciderTests methods passed on the isolated CI iPhone17/iOS27.0 simulator; no test skip/failure reported. Actual unsigned Release generic-iOS build and all post-steps passed. Local fallback selected Xcode27.1/SDK27.1; this is distinct from the original hosted Xcode26 preference. No app/test/dependency changes, signing or store delivery; original TestFlight workflow remains disabled/unchanged.
