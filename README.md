# CrosKeys

让 Chromebook 键盘在 Windows 11 下真正好用 —— 一个轻量的 Chromebook 控制中心。

**简体中文** | [English](README.en.md) | [Русский](README.ru.md)

> [!IMPORTANT]
> **仅适用于 Google Redrix（HP Elite Dragonfly 13.5" Chromebook，2022 款，Brya 平台，12 代 Intel）。**
> 其他 Chromebook 的 EC 通道、顶排键码、触摸板硬件都不同，本程序不保证可用。程序只会在界面里提示，不会阻止安装或运行。

---

## 它解决什么问题

Chromebook 装 Windows 后，键盘顶排 15 颗键会被识别成 F1–F12 / CapsLock / Win+L，和键帽上印的图标完全对不上；键盘背光会被原厂服务抢着改；风扇、触摸板、电池充电也没有现成的控制入口。CrosKeys 常驻系统托盘，把这些都接管过来，并提供一个统一的中文 / 英文 / 俄文图形界面。

## 功能一览

- **顶排 15 键重新映射**：后退、刷新、全屏、任务视图、截屏、屏幕亮度 ±、键盘背光、播放/暂停、麦克风静音、静音、音量 ±、锁屏，全部可重新录制
- **多媒体键 ⇄ F1–F12 模式**：一键切换（默认 `Ctrl+Alt+F`）
- **键盘背光**：0–100% 无级调节，背光键循环档位（0 / 20 / 40 / 60 / 80 / 100%）；接管原厂自动背光并在后台持续守护，原厂服务被开机启动项重新拉起时会自动再次停用，设定好的亮度不会被按键重新点亮，重启后也会恢复上次设定的亮度
- **屏幕亮度**：步进可选 1% / 2% / 5% / 10%，按住连发步长减半
- **风扇**：自动 / 安静 / 平衡 / 性能 / 手动，实时转速、占空比与温度
- **音量 / 麦克风静音 / 播放控制**
- **CapsLock 切换、触摸板开关、电池充电开关**（关机、重启后仍记忆；重新插拔充电器后 EC 会把充电模式复位，CrosKeys 也会在几秒内自动恢复你设定的状态）
- **触摸屏适配**：手指拖动即可 60 帧惯性滚动页面，滑块可直接拖动不误触翻页，按钮 / 开关 / 分段控件放大到手指尺寸，动作菜单按类别分组
- **开箱即用**：Python 运行时、PySide6 等依赖、CoolStar `ectool` / `crosecservice` 与 crosec 驱动包全部内置在 exe 里，全新 Windows 无需另装 Python、ectool 或其他运行环境
- **亮色 / 暗色主题，中文 / English / Русский 界面**，实时切换
- **轻量后台**：面板隐藏在托盘时自动降低轮询频率、跳过仅用于显示的查询，五个页面按需构建，长期常驻占用很低
- 开机自启（计划任务，最高权限，不弹 UAC），关闭窗口最小化到托盘

## 界面截图

| 控制中心 | 键盘映射 |
|---|---|
| ![控制中心](docs/screenshots/control_zh.png) | ![键盘映射](docs/screenshots/keyboard_zh.png) |
| **设备控制** | **设置** |
| ![设备控制](docs/screenshots/device_zh.png) | ![设置](docs/screenshots/settings_zh.png) |

![关于](docs/screenshots/about_zh.png)

## 安装

**前提**：Redrix 设备已安装 Windows 11（触摸板、音频等 CoolStar 基础驱动需就绪）。

CrosKeys 已经把运行所需的一切打进 exe：Python 运行时、PySide6 等依赖库、CoolStar `ectool.exe` / `crosecservice.exe` 和 crosec 驱动包（2.0.7）。全新系统**不需要**另外安装 Python、ectool 或 VC++ 运行库；如果系统里还没有 crosec 驱动，首次启动会自动安装。系统已装 `C:\Program Files\crosec\` 时优先用系统版本，否则自动解压内置副本到 `%LOCALAPPDATA%\CrosKeys\crosec\`。

1. 打开 [Releases](../../releases)，下载 `CrosKeys-v1.7.zip`（或直接下载 `CrosKeys.exe`）。
2. 解压后，在解压目录打开**管理员 PowerShell**，执行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

   脚本会把程序装到 `C:\Program Files\CrosKeys`（旧版 `%LOCALAPPDATA%\Programs\CrosKeys` 会被自动清理）、创建开始菜单快捷方式、注册登录计划任务并立即启动。
3. 不想装成自启也可以直接双击 `CrosKeys.exe`（会弹一次 UAC，触摸板开关需要管理员权限）。
4. 运行后看右下角托盘图标，双击打开控制面板；关闭窗口只是最小化到托盘，右键托盘图标可退出。

## 默认按键

| 顶排键 | 默认动作 | F1–F12 模式 |
|---|---|---|
| Esc | Esc | — |
| 后退 | 浏览器后退 | F1 |
| 刷新 | 浏览器刷新 | F2 |
| 全屏 | F11 | F3 |
| 窗口概览 | 任务视图（Win+Tab） | F4 |
| 截屏 | 截图（Win+Shift+S） | F5 |
| 亮度 − | 降低屏幕亮度 | F6 |
| 亮度 + | 提高屏幕亮度 | F7 |
| 键盘背光 | 循环档位 0/20/40/60/80/100% | F8 |
| 播放 / 暂停 | 播放 / 暂停 | F9 |
| 麦克风静音 | 切换麦克风静音 | F10 |
| 静音 | 系统静音 | F11 |
| 音量 − | 降低音量 | F12 |
| 音量 + | 提高音量 | — |
| 锁屏 | 锁定屏幕 | — |

其他默认快捷键：`Ctrl+退格` = Delete，`Ctrl+Alt+C` = 大小写锁定，`Ctrl+Alt+T` = 触摸板开关，`Ctrl+Alt+F` = 功能键模式。全部可在「键盘映射」页重新录制。

> 小提示：音量+ 在 Windows 里被识别成 CapsLock 扫描码，CrosKeys 运行时会把它接管为音量+，退出后恢复原状。

## 文件位置

| 内容 | 路径 |
|---|---|
| 程序 | `C:\Program Files\CrosKeys\CrosKeys.exe` |
| 配置 | `%APPDATA%\CrosKeys\config.json` |
| 运行日志 | `%APPDATA%\CrosKeys\app.log` |
| 内置工具缓存 | `%LOCALAPPDATA%\CrosKeys\crosec\`（ectool / crosecservice，仅系统未安装 crosec 时使用） |

## 从源码运行 / 构建

需要 Python 3.13（64 位）：

```powershell
pip install -r requirements.txt
python app.py
python -m PyInstaller --noconfirm CrosKeys.spec
```

## 设备适配说明

本项目**只为 Redrix 这一台机器适配**，代码里的硬件常量都来自真机实测：

- EC：CoolStar `ectool.exe` 2.0.7（随程序内置，系统已有 `C:\Program Files\crosec` 时优先用系统的）；键盘背光走 PWM 通道 `kb`，风扇 2 路；缺少 crosec 驱动时用内置驱动包自动安装
- 顶排键码：Windows 下按 F1–F12 顺序上报；音量+ = CapsLock（`0x14/0x3A`），锁屏键 = Win+L
- 触摸板：SetupAPI 按 HID 用途页 `UP:000D_U:0005` 匹配（本机为 `HID\ELAN2703&COL02`）
- 原厂背光服务：`crosecservice.exe`（启动时停用，退出时恢复；系统未安装时用内置副本）
- 屏幕亮度：WMI `root\wmi` 的 `WmiMonitorBrightnessMethods`

换到其他 Chromebook 需要改 `croskeys/ec.py`、`croskeys/keymap.py`、`croskeys/touchpad.py` 里的常量并重新实测；默认不支持，也不保证可用。

## 测试

`probe/` 下是开发时用的实测脚本：

| 脚本 | 作用 |
|---|---|
| `t_unit.py` | 纯逻辑单元检查（线程队列、配置迁移、键名表、可见 / 隐藏轮询节奏、日志轮转、内置 ectool 解析与解压、按键录制、背光接管守护与亮度漂移恢复、充电模式复位恢复、背光目标持久化、自启安装目录），不碰硬件 |
| `t_brightstep.py` | 亮度步进 1 / 2 / 5% 实测 |
| `t_ui.py` | 主题 / 语言切换、恢复默认绑定 |
| `shot.py [目录] [light\|dark] [zh\|en\|ru]` | 渲染 5 个页面截图 |
| `functest2.py` | 对安装版发送真实按键，验证 CapsLock / 触摸板 / 背光快捷键 |
| `t_touch.py` | 触摸屏适配检查：模拟手指滑动 / 拖动滑块 / 点按开关与导航、控件尺寸、分组菜单、60 帧滚动设置 |
| `bench_scroll.py` | 滚动性能基准：逐页测整窗重绘耗时（当前 2x DPI 约 10 ms / 帧） |
| `bench_flick.py` | 惯性滚动帧率实测：滑动后统计滚动事件频率（约 60 Hz） |

## 已知限制

- 低级键盘钩子无法区分内置与外接键盘：外接键盘的 F1–F12 也会触发顶排映射（需要原生 F 键时切到 F1–F12 模式）。
- 触摸板开关依赖管理员权限；手动启动 exe 会弹 UAC，计划任务自启不弹。
- 重新启用触摸板的瞬间背光会闪灭约 1 秒，随后自动恢复（键盘栈的行为，只能补偿）。
- 仅支持 Redrix；主题 / 语言切换会重建整个窗口，正在拖动的滑块会被松开。
- 触摸手势只覆盖页面滚动与控件操作；窗口拖动、缩放仍由 Windows 标题栏处理。

更详细的原理、踩坑记录与实测数据见 [docs/manual.zh-CN.md](docs/manual.zh-CN.md)（中文完整手册）。

## 许可证

[MIT](LICENSE)。第三方依赖：PySide6（LGPLv3）、pycaw、comtypes、pywin32。随程序内置的 CoolStar crosec 工具与驱动（`ectool.exe`、`crosecservice.exe`、crosec 驱动包）来自 [coolstar/driverinstallers](https://github.com/coolstar/driverinstallers)，按 GPL-2.0 分发，详见 [vendor/crosec/README.md](vendor/crosec/README.md)。
