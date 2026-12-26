# Silent Hill 1 (sh1pc) — Simplified Chinese PC & Android Porting Notes

🌐 [中文 (默认)](EXPERIENCE_NOTES.md) | **English** | [Back to Home](../README.en.md)

> Reference baseline: upstream [`SlickAmogus/sh1pc`](https://github.com/SlickAmogus/sh1pc)
> - PC branch base: `pc-port` @ `49f1a85a4`
> - Android merge base: `origin/android-port` @ `ee5f2bb71`
> - Hardware test device: RPMINI V2 (Snapdragon 865 / Android 13)

## 1. Disc Compatibility & Hardlinked Storage

- **Chinese disc compatibility**: `sh1pc`'s built-in Chinese mapping (`SHZH` v2 + `kanji_font_cn.inc`) targets the classic `goro / 十三月` disc (`SLPM_861.92`, `ku 16..41`, `HILL.` LBA `39364`). The `mede` AI-translated disc (`ku 2..15`, cleared `FONT16.TIM`) is incompatible.
- **Same-volume hardlinks**: Keep a single raw 2352-byte/sector `.bin` (~`588 MB`) and hardlink it into the PC build dir, portable PC `app\gamedata\`, and Android-only `android_port\app\src\main\assets_disc\gamedata_disc\` to avoid redundant SSD writes.
- **CHD evaluation**: `sh1pc` does not currently read `.chd` natively (disc reads live in 5 entry points: `PsyX_CDFS_Init`, `xa_player.c`, `fmv_player.cpp`, `lang_text.c`, `pc_retroachievements.c`). For smaller distribution size, the lowest-risk approach is bundling CHD and extracting `.bin` on first launch; native streaming requires integrating `libchdr` with Mode 2 Subheader checks and small-block caching.

## 2. Fonts, Text & Credits Layout

- **Dual-tier CJK fonts**:
  - `>12px` UI uses `HarmonyOS_Sans_SC_Medium.ttf` (`4x` supersampled `48x64` HD atlas + `HiresOverride`);
  - `<=12px` pixel mode uses `Fusion-Pixel 12px` monospace Simplified Chinese with zero stretching.
  - Dialogue `zh.pack` (1,358 unique Hanzi) currently retains the original disc's `16x16` bitmap (unsupervised `SimSun 15` matching scored only 51.4%); multimodal OCR mapping is recommended if vectorizing it later.
- **Non-overlapping credit layout**:
  - Window title: `pc_port/src/main_pc.c`
  - Title screen: two lines collided with the original `y=204` copyright line; moved to a **single centered bottom line (`y=215`)** in `src/bodyprog/events/title.c`.
  - Android unpacking screen: displayed subtly in `SetupActivity.java`.

## 3. Windows PC Portable Pitfalls

- **Clean root layout**: Keep only the windowless GUI launcher `SilentHill.exe` (compiled from `tools/launcher_stub.c`) at root; isolate all dependencies and config inside `app\`.
- **MinGW64 runtime DLLs**: Run `ldd` across both the main `.exe` and every `maps\*.dll` to catch `libgcc_s_seh-1.dll`, `libstdc++-6.dll`, `libwinpthread-1.dll`, `libjpeg-8.dll`, and `libopenal-1.dll`.
- **Hardware Ray Tracing rebuild trap**: After installing `mingw-w64-x86_64-vulkan-headers` in MSYS2, Ninja incremental builds will not automatically recompile `PsyX_rt.cpp` (guarded by `#if __has_include(<vulkan/vulkan.h>)`). Delete `PsyX_rt.cpp.obj` to force a rebuild and ship `gamedata\rt_materials.txt`.
- **CRT shader trap**: Omitting `gamedata\shaders\` during portable packaging breaks `crt-guest-advanced-hd.slangp`.
- **Updates disabled by default**: `.checkUpdates = 0` (`check_updates = 0` in config).

## 4. Android Tuning Baseline (Snapdragon 865 / Android 13)

- **Balanced sweet-spot defaults (scoped under `#ifdef __ANDROID__`, leaving PC untouched)**:
  - Disable heavy passes: `rayTracing=0` / `rt_*=0`, `msaaSamples=0` (GLES lacks MSAA blit), `volFog=0`, `perPixelLighting=0`, `flashlightShadows=0`
  - Frame stability: `fpsCap=60`, `vsync=1`, `renderScale=1.00`, `shadowMapSize=1024`, `flashlightMode=2` (note `Pc_FlashlightModeApply` re-derives `perPixelFlashlight=1` whenever `mode != 0`), `textureFilter=3` (Aniso 2x), `wholeMapExteriors=2` (auto)
  - Default filter: `postProcess=2` (`Scanlines`, using built-in GLES3 single-pass `PORT_SCANLINES` when `librashader` is absent)
  - Mobile UX: `touchControls=TouchControls_Auto`, `allowLooseFiles=1`, `checkUpdates=0` (`AppUpdate.java` off unless explicitly `1`)
- **Synced gameplay ergonomics**: `control_2d=1`, `control_2d_turn_speed=30`, `auto_reload=1`, `chara_face_anim2=1`, `cutscene_line_gap_ms=150`, `dream_blur_strength=0.90` (mirrored to `g_PsxFeedbackDampBlend`), `quick_weapon_switch=1`, `world_visibility_cells=4`, `region=jap`, `jp_language=zh`, `minimap=2`, `minimap_opacity=80`, `minimap_require_map=0`, `crt_aspect_trim=1.060`, `world_hscale=1.002`.
- **First-launch preset override trap**: Without a desktop launcher, Android defaults to `PC_SIMPLE_IN_GAME_ONLY=1`, causing `PcConfig_SimpleNewPlayer()` to apply the `NORMAL` preset on first launch and wipe tuned defaults. Skipped under `#ifndef __ANDROID__` to preserve `simpleMode=0`. When testing reinstalls, check for stale `config.cfg` under `/storage/<SD>/Android/media/com.silenthill.port/` on Android 11+.
- **Bundled disc & streaming unpack**: Place disc assets under Android-only `assets_disc/gamedata_disc/` (prevents desktop CMake copying and main-thread CRC32 stalls), add `'ttf','pack','lang','bin','chd'` to `noCompress`, and stream-extract via a 2 MB buffer in `SetupActivity` to `.tmp` → size check → atomic rename.
- **Adaptive Icon & persistent UI**:
  - Adaptive Icon: `432x432` foreground scaled to ~70% safe zone (`302x302`) over `#040205` background with `mipmap-anydpi-v26/ic_launcher*.xml` and `android:roundIcon` (no copyrighted foreground art is included in this repo).
  - Orientation button: `setAlpha(0.60f)`, override `setOrientationBis()` to no-op so SDL stops fighting rotation, tap to toggle landscape/portrait, long-press for gyro auto-rotate (550ms debounce, `SharedPreferences`), and recursively call `setDefaultFocusHighlightEnabled(false)` to remove Android 13 gamepad focus rings.
- **Audio & compiler traps**:
  - Android builds without OpenAL (`SH_NO_OPENAL`). `FmvShouldPreferSpuAudio()` routes FMV audio through the software SPU mixer when running on Android, avoiding a conflicting second `SDL_OpenAudioDevice`.
  - Clang rejects greedy `\x07` hex escapes followed by hex digits; use fixed-width octal `\007` in C string tables.
  - Keep `pc_config.c` LF-normalized and modify it in binary mode if scripting edits.
