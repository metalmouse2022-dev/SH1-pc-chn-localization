# Upstream PR Candidates (`SlickAmogus/sh1pc`)

🌐 [中文 (默认)](UPSTREAM_PR_CANDIDATES.md) | **English** | [Back to Home](../README.en.md)

This document evaluates which changes from our PC and Android localization work are clean, general-purpose contributions suited for upstream PRs to [`SlickAmogus/sh1pc`](https://github.com/SlickAmogus/sh1pc), versus personal/packaging customizations that should remain in this repository.

> Note: Upstream PRs, issues, and commit messages should be written in **English** and comply with `GNU GPL-3.0-or-later`. No upstream PRs have been opened automatically.

## 1. Recommended Upstream PRs (4 Independent Candidates)

### PR 1: Simplified Chinese UI Translations & Dual-Tier CJK Font Engine (High Priority)
- **Files**:
  - `pc_port/include/pc_kanji.h`
  - `pc_port/src/pc_kanji.c`
  - `pc_port/src/font_region.c`
  - `pc_port/src/lang_jpn.c`
  - `pc_port/src/lang_jpn_zh_extra.inc` (313 UI/menu/item entries)
  - `pc_port/src/lang_quick_cjk.inc` (377 Quick Options entries)
  - `pc_port/src/stubs/libgs_stub.c`
  - `src/screens/options/options.c`
- **Value**:
  - Persistent UTF-8 dynamic glyph slots (`0xF0xx..0xF9xx`) overcoming the old `ku 16..47` limit;
  - `4x` supersampled `HiresOverride` atlas when `hd_font=1`, crisp `12px` pixel font fallback when `hd_font=0`;
  - Smooth filtering fix in `Font_IsTextGlyphPrim` for HD CJK glyphs;
  - Full Simplified Chinese coverage for Title, Difficulty, Inventory, Pause, Confirm dialogs, PC Options, Quick Options, Touch Controls, Save/Load, and Results;
  - **Bugfix A**: `options.c` Reset-hint alignment using `Pc_LangMenuTextWidth(Pc_LangMenuText(hint))`;
  - **Bugfix B**: Replace greedy Clang `\x07` hex escapes with fixed-width octal `\007`.
- **Prep**: Keep font filenames cleanly optional/fallback and strip personal credits.

### PR 2: Android Single-Stream FMV Audio Routing via Software SPU (High Priority)
- **File**: `pc_port/src/fmv/fmv_player.cpp`
- **Value**: On `__ANDROID__` builds without OpenAL (`SH_NO_OPENAL`), returning `1` from `FmvShouldPreferSpuAudio()` when `PsyX_SPUSoftware` is `PSYX_AUDIO_STATE_RUNNING` prevents opening a conflicting second `SDL_OpenAudioDevice` over OpenSL ES (which caused silent FMVs).
- **Prep**: Remove diagnostic `FMV_ALOG` / `XA_ALOG` prints or guard them behind a debug flag.

### PR 3: Android Orientation Toggle, Gyro Auto-Rotate & Focus-Ring Fix
- **Files**:
  - `android_port/app/src/main/java/com/silenthill/port/SilentHillActivity.java`
  - `android_port/app/src/main/res/values/styles.xml`
- **Value**:
  - Override `setOrientationBis()` to a no-op so SDL stops overriding user orientation;
  - Top-center 60%-opacity toggle (tap landscape↔portrait, long-press gyro auto-rotate with 550ms debounce and `SharedPreferences` persistence);
  - Recursive `setDefaultFocusHighlightEnabled(false)` (API 26+) to remove Android 13 gamepad yellow/green focus rings;
  - Black fullscreen theme polish.

### PR 4: Android Adaptive Icon XML Scaffold
- **Files**:
  - `android_port/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml`
  - `android_port/app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml`
  - `android_port/app/src/main/res/values/colors.xml`
  - `android_port/app/src/main/AndroidManifest.xml` (`android:roundIcon`)
- **Value**: Eliminates white launcher borders on Android 13+; contains **no foreground bitmap** so upstream can supply its own official artwork.

## 2. Keep Out of Upstream (Personal Repo Only)

| Change | Location | Reason |
| --- | --- | --- |
| Personal credits | `title.c`, `main_pc.c`, `SetupActivity.java` | Distribution-specific attribution |
| Bundled disc auto-extraction | `SetupActivity.java`, `assets_disc/` | Upstream requires user-supplied discs only |
| Personal / device-specific defaults | `pc_config.c`, `AppUpdate.java` off by default | Personal preferences (1440p CRT / SD865 / 2D move / skipping `PcConfig_SimpleNewPlayer()`) |
| Chinese-only default app label | `strings.xml` | Would need `values-zh-rCN/strings.xml` instead of overwriting English default |
| PC launcher stub & PS1 scripts | `tools/*` | Personal portable packaging tooling |
