# 上游回馈 PR 候选评估（`SlickAmogus/sh1pc`）

🌐 **中文 (默认)** | [English](UPSTREAM_PR_CANDIDATES.en.md) | [返回主页](../README.md)

本文档评估了本项目在 PC 与 Android 移植中沉淀的改动，区分**适合以英文 PR 回馈上游 `SlickAmogus/sh1pc` 的通用贡献**与**应仅保留在个人仓库中的本地化定制**。

> 注意：向上游仓库提交 PR、Issue 与 Commit 时应遵循英文约定与 `GNU GPL-3.0-or-later` 许可；本项目**不会自动向上游开 PR**，需由维护者审阅拆分后逐项提交。

## 一、建议回馈上游的 4 个独立 PR

### PR 1：简体中文 UI 翻译与双层 CJK 字库引擎（最高优先级）
- **涉及文件**：
  - `pc_port/include/pc_kanji.h`
  - `pc_port/src/pc_kanji.c`
  - `pc_port/src/font_region.c`
  - `pc_port/src/lang_jpn.c`
  - `pc_port/src/lang_jpn_zh_extra.inc`（313 条 UI/菜单/物品词条）
  - `pc_port/src/lang_quick_cjk.inc`（377 条快捷选项词条）
  - `pc_port/src/stubs/libgs_stub.c`
  - `src/screens/options/options.c`
- **核心价值**：
  - 引入持久化 UTF-8 动态字形槽（`0xF0xx..0xF9xx`），突破旧 `ku 16..47` 码位限制；
  - `hd_font=1` 时通过 `4x` 超采样 `HiresOverride` 渲染锐利高清汉字，`hd_font=0` 时回退 `12px` 像素点阵字无拉伸；
  - 修正 `Font_IsTextGlyphPrim` 对高清 CJK 图元的平滑过滤；
  - 补齐标题、难度、背包、暂停、确认框、PC 选项、快捷选项、触控设置、存档与结算界面简体中文；
  - **独立 Bug 修复 1**：`options.c` 重置提示居中计算改为 `Pc_LangMenuTextWidth(Pc_LangMenuText(hint))`；
  - **独立 Bug 修复 2**：将 Clang 严格模式报错的 `\x07` 贪婪十六进制转义改为定长 `\007`。
- **剥离说明**：提交前需剔除个人字体文件名强假设（保持通用可选回退）与个人署名。

### PR 2：Android 单路软件 SPU FMV 音频路由（最高优先级）
- **涉及文件**：`pc_port/src/fmv/fmv_player.cpp`
- **核心价值**：在 `__ANDROID__` 且无 OpenAL（`SH_NO_OPENAL`）环境下，当 `PsyX_SPUSoftware` 处于运行态（`PSYX_AUDIO_STATE_RUNNING`）时，`FmvShouldPreferSpuAudio()` 返回 `1`，复用单一音频流避免在 OpenSL ES 上双开 `SDL_OpenAudioDevice` 导致过场无声。
- **剥离说明**：提交时移除调试期临时 `FMV_ALOG` / `XA_ALOG` 日志，或置于编译宏开关之后。

### PR 3：Android 屏幕方向按钮、陀螺仪自动旋转与手柄焦点框修复
- **涉及文件**：
  - `android_port/app/src/main/java/com/silenthill/port/SilentHillActivity.java`
  - `android_port/app/src/main/res/values/styles.xml`
- **核心价值**：
  - 覆写 `setOrientationBis()` 为空方法，避免 SDL 抢占屏幕方向；
  - 顶部居中 60% 透明度常驻切换按钮：点按切换横↔竖，长按开关陀螺仪自动旋转（550ms 防抖，`SharedPreferences` 持久化）；
  - 递归调用 `setDefaultFocusHighlightEnabled(false)`（API 26+），彻底消除 Android 13 手柄黄绿焦点框；
  - 完善纯黑全屏主题配置。

### PR 4：Android Adaptive Icon XML 脚手架
- **涉及文件**：
  - `android_port/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml`
  - `android_port/app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml`
  - `android_port/app/src/main/res/values/colors.xml`
  - `android_port/app/src/main/AndroidManifest.xml`（补充 `android:roundIcon`）
- **核心价值**：消除 Android 13+ 桌面图标白边；**不包含前景位图**，由上游填入官方图标。

## 二、不建议提交上游（保留在个人分支/本仓库）

| 改动内容 | 涉及位置 | 原因 |
| --- | --- | --- |
| 个人署名文案 | `title.c`、`main_pc.c`、`SetupActivity.java` | 属于个人移植/汉化发行标识 |
| 内置光盘镜像自动解包 | `SetupActivity.java`、`assets_disc/` | 上游严格要求用户自备镜像，不内置光盘 |
| 个人/特定设备默认参数 | `pc_config.c`、`AppUpdate.java` 默认关更新 | 涉及个人偏好（1440p CRT / 骁龙 865 / 2D 移动参数 / 跳过首启 `SimpleNewPlayer`） |
| 仅中文桌面图标名（`寂静岭`） | `strings.xml` | 若提交上游应放到 `values-zh-rCN/strings.xml` 而非覆盖默认英文 |
| PC 启动器与 PowerShell 打包脚本 | `tools/*` | 属于个人便携分发工具链 |
