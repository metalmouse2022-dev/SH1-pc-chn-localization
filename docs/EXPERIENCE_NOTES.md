# 《寂静岭 1》（sh1pc）简中 PC & Android 移植/汉化经验总结

🌐 **中文 (默认)** | [English](EXPERIENCE_NOTES.en.md) | [返回主页](../README.md)

> 基线参考：上游 [`SlickAmogus/sh1pc`](https://github.com/SlickAmogus/sh1pc)
> - PC 分支基线：`pc-port` @ `49f1a85a4`
> - Android 合并基线：`origin/android-port` @ `ee5f2bb71`
> - 实机验证设备：RPMINI V2（骁龙 865 / Android 13）

## 1. 镜像兼容性与零拷贝硬链接方案

- **汉化镜像兼容性**：`sh1pc` 内置中文（`SHZH` v2 + `kanji_font_cn.inc`）对应经典 `goro / 十三月` 版（`SLPM_861.92`，`ku 16..41`，`HILL.` LBA `39364`）；`mede` AI 汉化盘（`ku 2..15`、清空 `FONT16.TIM`）不兼容。
- **同盘硬链接节省 SSD 写入**：唯一一份 `.bin`（约 `588 MB`，2352 字节原始扇区）可通过同盘 NTFS 硬链接共享至 PC 构建目录、PC 便携版 `app\gamedata\` 与安卓专属 `android_port\app\src\main\assets_disc\gamedata_disc\`。
- **CHD 评估结论**：`sh1pc` 源码暂未原生支持直读 `.chd`（读盘入口集中于 5 处：`PsyX_CDFS_Init`、`xa_player.c`、`fmv_player.cpp`、`lang_text.c`、`pc_retroachievements.c`）。如需瘦身发行体积，低风险方案是“打包 CHD、首次启动流式解压 `.bin`”；直读则需接入 `libchdr`（并校验 Mode 2 Subheader 与加小块缓存）。

## 2. 字体、文本与署名

- **双层中文字体**：
  - `>12px` UI 使用 `HarmonyOS_Sans_SC_Medium.ttf`（`4x` 超采样 `48x64` HD 图集 + `HiresOverride`）；
  - `<=12px` 像素字模式使用 `Fusion-Pixel 12px 等宽 简体` 点阵无拉伸。
  - 剧情 `zh.pack`（1,358 个去重汉字）暂保留原盘 `16x16` 位图（无监督 `SimSun 15` 匹配准确率仅 51.4%），后续如需矢量化建议使用多模态 OCR 辅助映射。
- **署名布局经验**：
  - 窗口标题：`pc_port/src/main_pc.c`
  - 标题画面：两行容易压到原版 `y=204` 版权行，改为**底部单行居中（`y=215`）**（`src/bodyprog/events/title.c`）。
  - 安卓解包页：在 `SetupActivity.java` 进度界面同步展示非侵入式说明文字。

## 3. PC 便携版坑点记录

- **极简根目录**：便携版根目录仅保留 `tools/launcher_stub.c` 编译的无黑框启动器 `SilentHill.exe`，所有运行依赖与配置全部收入 `app\`。
- **MinGW64 依赖收集**：须同时用 `ldd` 扫描主 `.exe` 与全部 `maps\*.dll`，补齐 `libgcc_s_seh-1.dll`、`libstdc++-6.dll`、`libwinpthread-1.dll`、`libjpeg-8.dll`、`libopenal-1.dll`。
- **硬件光追（RT）编译陷阱**：MSYS2 安装 `mingw-w64-x86_64-vulkan-headers` 后，Ninja 增量构建不会重编使用 `#if __has_include(<vulkan/vulkan.h>)` 判定的 `PsyX_rt.cpp`，须删除 `PsyX_rt.cpp.obj` 强制重编，并保留 `gamedata\rt_materials.txt`。
- **CRT 滤镜失效陷阱**：打包脚本若漏拷 `gamedata\shaders\`，会导致 `crt-guest-advanced-hd.slangp` 报错失效。
- **默认跳过更新**：源码 `.checkUpdates = 0`（PC 配置 `check_updates = 0`）。

## 4. 安卓版优化基准（骁龙 865 / Android 13）

- **画质甜点档（仅 `#ifdef __ANDROID__`，不改动 PC 默认）**：
  - 关闭重负载：`rayTracing=0` / `rt_*=0`、`msaaSamples=0`（GLES 本身不支持 MSAA blit）、`volFog=0`、`perPixelLighting=0`、`flashlightShadows=0`
  - 稳帧参数：`fpsCap=60`、`vsync=1`、`renderScale=1.00`、`shadowMapSize=1024`、`flashlightMode=2`（注意 `Pc_FlashlightModeApply` 会按 `mode != 0` 重推 `perPixelFlashlight=1`）、`textureFilter=3`（Aniso 2x）、`wholeMapExteriors=2`（auto）
  - 默认滤镜：`postProcess=2`（`Scanlines`，安卓无 `librashader` 时自动走内置 GLES3 单 Pass `PORT_SCANLINES`）
  - 移动端选项：`touchControls=TouchControls_Auto`、`allowLooseFiles=1`、`checkUpdates=0`（`AppUpdate.java` 默认关闭，仅显式为 `1` 开启）
- **PC 同步体验参数**：`control_2d=1`、`control_2d_turn_speed=30`、`auto_reload=1`、`chara_face_anim2=1`、`cutscene_line_gap_ms=150`、`dream_blur_strength=0.90`（同步写入 `g_PsxFeedbackDampBlend`）、`quick_weapon_switch=1`、`world_visibility_cells=4`、`region=jap`、`jp_language=zh`、`minimap=2`、`minimap_opacity=80`、`minimap_require_map=0`、`crt_aspect_trim=1.060`、`world_hscale=1.002`。
- **首启预设覆盖大坑**：无启动器的安卓默认 `PC_SIMPLE_IN_GAME_ONLY=1`，首次无 `config.cfg` 启动会触发 `PcConfig_SimpleNewPlayer()` 套用 `NORMAL` 预设覆盖全部调优值；已在 `#ifndef __ANDROID__` 下跳过自动覆盖与预设弹窗，保持 `simpleMode=0`。覆盖安装调试时注意检查旧 `config.cfg` 残留（Android 11+ 可能位于 `/storage/<SD>/Android/media/com.silenthill.port/`）。
- **内置镜像与后台流式解包**：镜像放在仅安卓可见的 `assets_disc/gamedata_disc/`（避免桌面 CMake 误拷贝与主线程 CRC32 卡顿），`noCompress` 含 `'ttf','pack','lang','bin','chd'`；在 `SetupActivity` 后台线程用 2 MB 缓冲流式写 `.tmp` → 校验大小 → 原子重命名并拉起游戏。
- **桌面图标与常驻交互**：
  - 自适应图标（Adaptive Icon）：`432x432` 前景按 ~70% 安全区缩放（`302x302`），深色底 `#040205` + `mipmap-anydpi-v26/ic_launcher*.xml` + `android:roundIcon`，消除桌面图标白边（注：本仓库不含版权前景位图）。
  - 横竖屏常驻按钮：`setAlpha(0.60f)`（60% 透明度）；覆写 `setOrientationBis()` 为空防 SDL 抢方向；点按切横↔竖，长按切陀螺仪自动旋转（550ms 防抖，`SharedPreferences` 持久化）；递归调用 `setDefaultFocusHighlightEnabled(false)` 消除 Android 13 手柄黄绿焦点框。
- **音频与编译避坑**：
  - 安卓无 OpenAL（`SH_NO_OPENAL`），`FmvShouldPreferSpuAudio()` 改为安卓运行软件 SPU 时直接走单路混音，避免再开第二个 `SDL_OpenAudioDevice`；`xa_player.c`/`fmv_player.cpp` 保留一次性低开销 `SH_XA`/`SH_FMV` logcat 标签。
  - Clang 严格解析 `\x07` 后的十六进制字符会报越界，C 中文表内统一替换为定长八进制 `\007`。
  - `pc_config.c` 保持 LF 换行（若批处理脚本涉及修改，请使用二进制模式保留原文件特殊字节）。
