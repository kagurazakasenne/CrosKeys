# CrosKeys — Chromebook 键盘适配控制中心

> **⚠️ 适用设备：本程序仅适用于 Google Redrix（Chromebook 设备）。**
> Redrix 是 Google 的参考设计代号，对应零售机型为 **HP Elite Dragonfly 13.5 英寸 Chromebook（2022 款，第 12 代英特尔酷睿 / Brya 平台）**。
> 其他 Chromebook 机型的 EC PWM 通道、顶排键码上报、触摸板 HID 设备、原厂背光守护服务都不相同，本程序不保证可用。
> 该提示同样显示在程序界面的「**控制中心**」页顶部横幅与「**关于**」页中（中 / 英 / 俄三语），安装与启动不做任何机型校验或限制。
>
> 运行环境：上述 Redrix 设备安装 Windows 11（CoolStar 触摸板 / 音频等基础驱动就绪）。**无需另装 Python 或 ectool**——Python 运行时、PySide6 等依赖、VC++ 运行库、CoolStar `ectool.exe` / `crosecservice.exe` 与 7 个签名 crosec 驱动包都已内置在 `CrosKeys.exe` 中，缺少 crosec 驱动时首次启动会自动安装
> 版本：**1.7**（2026-12-28）　作者：WorkBuddy AI

CrosKeys 是一个单文件常驻小工具（Apple 风格界面，PySide6 实现），用来解决 **Chromebook 标准键盘（15 键顶排）与 Windows 标准键盘之间的冲突**，并把手动控制能力补上：

- 顶排 15 颗键 → 映射成 Windows 下真正有用的动作（后退、刷新、全屏、任务视图、截屏、亮度 ±、键盘背光、播放/暂停、麦克风静音、静音、音量 ±、锁屏）
- 键盘背光：0–100% 无级调节 + 背光键循环档位（0 / 20 / 40 / 60 / 80 / 100%），并接管原厂自动背光（后台持续守护，原厂服务被开机启动项重新拉起时自动再次停用）
- 风扇：自动 / 安静 / 平衡 / 性能 / 手动占空比，实时转速与温度（在控制中心）
- 屏幕亮度、系统音量、麦克风静音、播放控制
- 把 `Ctrl + 退格` 变成真正的 Delete
- 一键切换「多媒体键 ⇄ F1–F12」模式（默认 `Ctrl+Alt+F`，可在键盘映射页、控制中心、设置页重新录制）
- 大小写锁定（CapsLock）切换、触摸板开/关、电池充电开/关（关机后仍记忆）
- **v1.2 新增**：菜单逻辑重整为 5 页（控制中心 / 键盘映射 / 设备控制 / 设置 / 关于）；设置页可切换**亮色 / 暗色主题**与**中文 / English / Русский 语言**（实时生效）；修复**亮度快捷键卡顿**；控制中心与关于页显示「仅适用于 Redrix 设备」提示横幅
- **v1.3 新增**：屏幕亮度分级可调——设置页「亮度步进」可选 1% / 2% / 5% / 10%（默认 5%，共 21 级；按住连发步长减半），解决亮度快捷键只有 10% 一档、分级太少的问题
- **v1.3 修订**：全量代码审查——修复跨线程 COM 复用、配置迁移残留 `top_labels`、CapsLock 连续切换竞态、浏览器键名错位等缺陷；清理无用图标 / 函数 / 配置项；轮询交替采集、`fan_count` 缓存、日志文件轮转、`optimize=1` 等效率优化（详见第十五节）
- **v1.4 新增**：触摸屏适配——页面支持手指惯性滑动（QScroller），滑块可直接用手指拖动且不触发翻页，全部按钮 / 开关 / 分段控件 / 菜单放大到适合手指点击的尺寸，动作下拉菜单按类别拆成 7 个子菜单（详见第十六节）
- **v1.5 新增**：① 滚动流畅度——去掉每张卡片上的软件阴影（2x DPI 下每帧 60–85 ms 的卡顿元凶）并缓存字体，整窗重绘由约 15 fps 提升到约 95 fps，惯性滚动稳定 60 帧；② 开箱即用——内置 CoolStar crosec 2.0.7 的 `ectool.exe`、`crosecservice.exe` 与 7 个签名驱动包，系统没有 crosec 时自动解压到用户目录、缺少驱动时自动安装，全新 Windows 无需安装 Python、ectool 或其他环境
- **v1.6 新增**：修复背光「设好又自己亮」——原厂 `crosecservice.exe` 被登录启动项（`ProgramData\...\Startup\crosecservice.lnk`）在登录时重新拉起，与首次停用形成竞态；改为后台每秒守护（Toolhelp32 枚举 + `TerminateProcess`，不再派生子进程），发现即停用并恢复用户设定亮度；同时修复录制按键切换目标/主题切换后旧控件卡住、录制后自动重复误触发、风扇模式切换阻塞 UI、开机自启失败不回弹等缺陷，并做了一轮效率优化（详见第十八节）
- **v1.7 新增**：① **重新插拔充电器后保留充电设置**——EC 在每次插入适配器时会把 `chargecontrol` 复位为 `normal`，现在轮询会识别并立即写回你设定的模式（关闭充电则恢复为 `idle`，日志 `power: charge mode was normal, restored idle`）；② **后台资源优化**——窗口隐藏到托盘时轮询降频（5 秒一次，只查背光占空比与电池/充电模式），窗口显示时 2.5 秒一次；四个非首页页面首次进入时才创建；亮度目标写入配置，重启后不会因 EC 瞬时读 0 被清零（详见第十九节）
- 所有动作都可在界面里**重新录制按键**

---

## 一、文件清单

| 文件 | 说明 |
|---|---|
| `CrosKeys.exe` | 单文件程序（47,272,198 字节，约 45 MB，已内置 Python 3.13 运行时、PySide6 等全部依赖、VC++ 运行库，以及 CoolStar crosec 2.0.7 的 `ectool.exe` / `crosecservice.exe` / 7 个签名驱动包；目标机无需安装 Python、ectool 或 VC++ 运行库；清单为 `requireAdministrator`，启动会弹一次 UAC） |
| `install.ps1` | 安装脚本（需管理员）：复制到 `C:\Program Files\CrosKeys`（并清理旧版 `%LOCALAPPDATA%\Programs\CrosKeys`）、建开始菜单快捷方式、注册登录计划任务（最高权限、免 UAC 自启）、清理旧自启项与旧背光守护、启动 |
| `使用说明.md` | 本文件 |
| `源代码\` | 完整 Python 源码（与工作区 `croskeys\` 同步）与 `probe\` 实测脚本 |

安装后本机位置：

```
程序        C:\Program Files\CrosKeys\CrosKeys.exe
配置        %APPDATA%\CrosKeys\config.json
运行日志    %APPDATA%\CrosKeys\app.log
内置工具缓存 %LOCALAPPDATA%\CrosKeys\crosec\        （仅系统未安装 crosec 时使用）
开机自启    计划任务 \CrosKeys
            触发器  登录时（延迟 3 秒），交互式令牌
            权限    最高权限（RunLevel Highest）
            操作    "<路径>\CrosKeys.exe" --minimized
```

> 为什么用计划任务而不是注册表 Run：**关闭触摸板需要管理员权限**（要禁用/启用 HID 设备本身，见第七节），
> 用计划任务以最高权限启动，开机自启时**不会弹 UAC**；手动双击 exe 或点开始菜单时才会弹一次 UAC。

---

## 二、安装与卸载

### 安装

1. 右键 `install.ps1` →「使用 PowerShell 运行」（或在管理员 PowerShell 中 `powershell -ExecutionPolicy Bypass -File .\install.ps1`）。
2. 或者直接双击 `CrosKeys.exe`（同意 UAC），在「关于」页打开「开机自动启动」——程序会自动把 exe 复制到 `C:\Program Files\CrosKeys` 并注册计划任务（Program Files 不可写时退回 `%LOCALAPPDATA%\Programs\CrosKeys`）。

依赖：Windows 11（CoolStar 触摸板 / 音频等基础驱动就绪）。运行所需环境已全部内置在 exe 里，**不需要**另装 Python、PySide6、VC++ 运行库或 ectool；系统已有 `C:\Program Files\crosec\` 时优先使用系统版本，否则自动解压内置副本到 `%LOCALAPPDATA%\CrosKeys\crosec\`；`crosecbus.sys` 不存在而 `ACPI\GOOG0004` 设备存在时，首次启动会自动用内置驱动包安装（`pnputil /add-driver … /install`）。

> 关于适用机型：程序只在界面里做提示（控制中心顶部横幅 + 关于页），**不做安装限制、不做机型校验、不拦截启动**；Redrix 的说明见文档开头的「适用设备」。

### 卸载

```powershell
# 1. 退出程序（托盘右键 → 退出）
# 2. 删除自启任务与文件（管理员 PowerShell）
Unregister-ScheduledTask -TaskName 'CrosKeys' -Confirm:$false
Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'CrosKeys' -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:ProgramFiles\CrosKeys"
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\Programs\CrosKeys" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\CrosKeys" -ErrorAction SilentlyContinue
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\CrosKeys.lnk"
Remove-Item -Recurse -Force "$env:APPDATA\CrosKeys"
```

退出时程序会自动把原厂的 `crosecservice.exe` 重新拉起来，恢复出厂行为。
（若卸载前关闭过充电，EC 会保持 IDLE；退出前请在「设备控制」页把充电开关打开，或执行 `ectool chargecontrol normal`。）

---

## 三、界面（v1.2：5 个页面）

左侧 228px 侧边栏 + 系统托盘（关闭窗口最小化到托盘，双击图标打开），侧边栏底部显示版本号 `v1.7`。

| 页面 | 图标 | 功能 |
|---|---|---|
| **控制中心** | 控制 | 顶部**「仅适用于 Redrix 设备」提示横幅**（琥珀色，三语）；一页总览：风扇模式（自动 / 安静 / 平衡 / 性能 / 手动，分段控件在标题下方；双风扇 RPM / 占空比、EC 各温度点、手动占空比滑块、恢复自动温控）、功能键模式卡片（开关 + 快捷键录制）、快捷操作（2 列按钮：背光循环、风扇模式循环、截屏、任务视图、锁屏等）、屏幕亮度、系统音量与麦克风、常用快捷键一览 |
| **键盘映射** | 键盘 | 顶部说明卡（解释本页作用：把 Chromebook 顶排按键适配为 Windows 键位布局）；顶排 15 键逐行映射（`录制按键` 重新绑定物理键、右侧下拉选择动作、当前扫描码/输出提示）；**功能键模式快捷键行**（多媒体键 ⇄ F1–F12，与顶排功能键放在一起）；Delete 键（Ctrl+退格）录制；**大小写锁定**（开关 + 当前状态 + 快捷键录制，v1.2 从设备页移入）；「恢复默认」按钮 |
| **设备控制** | 滑块 | ① **键盘背光**：开关、大号百分比、滑块、档位按钮、`接管背光（停用原厂自动背光）` 开关、背光循环快捷键录制　② **触摸板**：开关 + 当前状态 + 快捷键录制　③ **电池充电**：开关 + 电量百分比 + 当前充电状态 + 模式说明 |
| **设置** | 齿轮 | ① 外观：主题（亮色 / 暗色）、语言（中文 / English / Русский），选择后界面立即重建　② 通用：开机自动启动、关闭到托盘、**亮度步进（1% / 2% / 5% / 10%）**、打开面板快捷键录制 |
| **关于** | 信息 | 版本 1.7、**「仅适用于 Redrix 设备」提示横幅**、依赖状态检测（EC / 钩子 / WMI 亮度 / Core Audio）、配置路径、退出按钮 |

**v1.2 菜单调整说明**（相对 v1.1）：

- 删除了独立的「风扇」页（与控制中心重复）与「快捷键」页（与各功能页重复）；原「背光」页并入「设备控制」。
- 原「键盘」页更名为「**键盘映射**」并增加功能说明卡；原「设备」页更名为「**设备控制**」。
- CapsLock 归入「键盘映射」；功能键模式快捷键同时出现在「键盘映射」顶排区与「控制中心」功能键模式卡片。
- 现在每个功能只有一个归属页，不再有重复分类；「设置」只放全局偏好（主题 / 语言 / 自启 / 托盘 / 打开面板快捷键）。

界面规范：Apple HIG 风格 —— SF 风格字体（Segoe UI Variable）、亮色主题浅灰底 `#F5F5F7` + 白色圆角卡片（12px 圆角、1px `#E5E5EA` 描边）+ 蓝色强调 `#0071E3`；暗色主题底色 `#1C1C1E` + 卡片 `#2C2C2E` + 强调色 `#0A84FF`。分段控件 / 开关 / 滑块 / 导航项 / 托盘菜单全部按主题取色自绘。

---

## 四、顶排 15 键：实测键码与默认映射

用低级键盘钩子抓到的真实键码（`probe\keyprobe.py`，按实物从左到右）：

| # | 键（实物） | 系统上报 | 扫描码 / vk | 默认动作 | 功能键模式下 |
|---|---|---|---|---|---|
| 1 | Esc | Esc | 0x01 / 0x1B | 发送 Esc | 不变 |
| 2 | ← 向左箭头 | **F1** | 0x3B / 0x70 | 浏览器后退 | 发送 F1 |
| 3 | ⟳ 刷新箭头 | **F2** | 0x3C / 0x71 | 浏览器刷新 | 发送 F2 |
| 4 | ⛶ 全屏形状 | **F3** | 0x3D / 0x72 | 全屏（发送 F11） | 发送 F3 |
| 5 | ▦ 窗口概览 | **F4** | 0x3E / 0x73 | 任务视图（Win+Tab） | 发送 F4 |
| 6 | ◉ 方框中间一个圆（截屏） | **F5** | 0x3F / 0x74 | 截屏（Win+Shift+S） | 发送 F5 |
| 7 | 亮度下降 | **F6** | 0x40 / 0x75 | 屏幕亮度 − | 发送 F6 |
| 8 | 亮度上升 | **F7** | 0x41 / 0x76 | 屏幕亮度 + | 发送 F7 |
| 9 | 键盘背光 | **F8** | 0x42 / 0x77 | 键盘背光循环切换 | 发送 F8 |
| 10 | 播放 / 暂停 | **F9** | 0x43 / 0x78 | 播放 / 暂停 | 发送 F9 |
| 11 | 麦克风静音 | **F10** | 0x44 / 0x79 | 麦克风静音 / 取消 | 发送 F10 |
| 12 | 声音静音 | **F11** | 0x57 / 0x7A | 系统静音开关 | 发送 F11 |
| 13 | 声音减小 | **F12** | 0x58 / 0x7B | 音量 − | 发送 F12 |
| 14 | 声音增大 | **CapsLock**（0x14 / 0x3A） | 0x3A / 0x14 | 音量 + | 不变 |
| 15 | 锁屏 | **Win + L** | 0x26 / 0x4C + Win | 锁定屏幕（外部 `rundll32` 调 `LockWorkStation`） | 不变 |

> 关键发现：这块板子的 EC / CoolStar 驱动把顶排按 **ChromeOS 的 F1–F12 位置**上报（所以背光键就是 F8），音量+ 被映射成了 CapsLock 的扫描码，锁屏键直接发 Win+L。这就是"背光键不好用、音量+ 变成大写锁定、功能键和 Windows 不一样"的根源。

**功能键模式**：默认关闭（多媒体键）。按 `Ctrl+Alt+F` 或键盘映射页 / 控制中心的分段控件可切换；打开后顶排第 2–13 颗键依次输出 F1–F12（即 Windows 标准功能键），Esc / 音量+ / 锁屏 不变。

**Delete**：默认 `Ctrl + 退格` → 发送真正的 Delete（发送前临时松开物理 Ctrl，所以不会变成 Ctrl+Delete，只删光标后一个字符）。

**默认全局快捷键**（共 22 条绑定，含顶排 15 键）：

| 快捷键 | 动作 |
|---|---|
| `Ctrl+Alt+C` | 大小写锁定（CapsLock）开 / 关 |
| `Ctrl+Alt+T` | 触摸板 开 / 关 |
| `Ctrl+Alt+F` | 多媒体键 ⇄ F1–F12 功能键模式 |
| `Ctrl+退格` | 发送 Delete |

v1.2 起，`hk_volume_up/down/mute`、`hk_brightness_up/down`、`hk_play_pause`、`hk_next`、`hk_prev` 这 9 个旧组合键已**退役**（它们由顶排物理键直接完成，避免重复分类）：旧配置载入时会被自动过滤掉，不影响其他绑定。

---

## 五、为什么背光键"总是不好用"——以及接管

实测结论：

1. 背光硬件是 EC 的 PWM 通道 `kb`（0–65535），`ectool pwmsetduty kb <值>` 立即生效。
2. 顶排背光键上报为 **F8**，Windows 和驱动都不处理 F8 → 按了没反应。
3. CoolStar 的 `crosecservice.exe` 是"原厂自动背光"守护：它在**任意按键**时把背光淡入到 100%、闲置约 5 秒后淡出到 0（实测 0→16%→64%→100%→…→0）。它一覆盖，任何手动亮度都会被下一次按键冲掉。
4. 早期验证过的无效路径：`ectool pwmsetkblight`（返回成功但状态一直 disabled）、`rgbkbd`（EC 返回 INVALID_COMMAND，本板无 RGB）、HID `GOOG0002` 写报告（返回成功但不变亮度）。

所以 CrosKeys 的做法：

- 启动时停用 `crosecservice.exe`（设备控制页「接管背光」开关，默认开），退出时再把它拉起来；
- 背光键（F8）由程序接管，按一次在 `0 → 20% → 40% → 60% → 80% → 100% → 0` 循环，写 EC PWM；
- 设备控制页 / 控制中心可任意拖动 0–100%，背光稳定保持在你设定的亮度，打字不会再被改。

> 如果想恢复原厂"打字点亮、闲置熄灭"的行为：把「接管背光」关掉即可（此时亮度设置会被按键覆盖）。

---

## 六、设备控制页

### 6.1 键盘背光（v1.2 从独立页并入）

- 开关（开/关，关闭即写 PWM 0，重新打开恢复上次百分比）、大号百分比、滑块（0–100%，松手写入）、档位按钮（0 / 20 / 40 / 60 / 80 / 100%）。
- `接管背光（停用原厂自动背光）` 开关。
- 背光循环快捷键录制（默认未绑定组合键，F8 已可直接循环）。

### 6.2 触摸板

- 通过 **SetupAPI / PnP 禁用或启用触摸板 HID 设备本身**（本机为 `HID\ELAN2703&COL02\...`，按 `UP:000D_U:0005` 用途页在 HID 类中枚举匹配），需要管理员权限。
- 实测：只改注册表 `HKCU\...\PrecisionTouchpad\Status\Enabled = 0` **无效**（触摸板照样能动），所以必须走 PnP。
- 关闭后触摸板立即不响应，外接鼠标不受影响；禁用状态由 Windows 记住，重启后保持；CrosKeys 也会按 `config.json` 里的 `touchpad.enabled` 在启动时重新应用一次。
- 默认快捷键 `Ctrl+Alt+T`，可在本页或键盘映射页的快捷键行重新录制。
- **已知怪癖（已自动补偿）**：重新启用触摸板时，键盘栈会在约 1 秒后把 EC 背光 PWM 清零一次。CrosKeys 在启用后等待 1.6 秒检查占空比，若被清零则立即写回**用户期望的亮度目标**（日志：`touchpad: backlight was reset to ..., restoring ...`）。
  - v1.2 修复的边界情况：如果用户在这 1.6 秒等待期间按了 F8 或拖了滑块，旧逻辑会用"启用前的旧值"覆盖新设定。现在程序单独记录**目标占空比** `_bl_target`（`set_backlight` / `set_backlight_async` / 启动恢复时写入），补偿时以目标值为准，且等待在独立线程上执行，不占用快捷键执行线程。

### 6.3 电池充电

- 直接控制 EC 的充电模式：`ectool chargecontrol normal`（允许充电）/ `ectool chargecontrol idle`（停止充电，插电时由适配器直接供电，不向电池充电）。
- 设备控制页显示：开关、电池电量百分比、当前状态（`正在充电 / 允许充电 / 已停止充电 / 强制放电`）、模式说明。电量与状态每 5 秒从 `ectool battery` 刷新（窗口显示时每 2 次轮询读一次，隐藏到托盘时每 5 秒一次）。
- **无快捷键**（按要求）；**可持久化**：开关状态写入 `config.json` 的 `power.charge_enabled`，CrosKeys 每次启动/解锁后都会读取并把 EC 设成对应模式（`apply_saved_power`，日志 `power: re-applied charge_enabled=... ok=... mode=...`）。EC 本身掉电不保留该模式，所以由程序在登录后自动恢复。
- **重新插拔充电器后自动恢复（v1.7）**：EC 在每次插入适配器时会把 `chargecontrol` 复位为 `normal`，导致「关闭充电」失效。现在轮询每次都会读取当前充电模式并与期望值比对（`charge_enabled=false` 期望 `idle`，`true` 期望 `normal`），不一致就立即写回并回读确认，日志 `power: charge mode was normal, restored idle ok=True mode=idle`；适配器插拔（AC 状态变化）时还会强制立即检查一次，不必等下一轮。用户主动切换开关时置忙标志 `_charge_busy`，避免守护与手动操作互相覆盖。
- 如果某次没有运行 CrosKeys，可手动执行：`"C:\Program Files\crosec\ectool.exe" chargecontrol normal|idle`。

---

## 七、大小写锁定（CapsLock，v1.2 位于键盘映射页）

- Chromebook 键盘**没有 CapsLock 键**（顶排第 14 颗被驱动上报成 CapsLock 扫描码，但已被 CrosKeys 用作「音量 +」）。所以 CrosKeys 用**快捷键 / 键盘映射页开关**来切换大写锁定。
- 实现：程序向系统**合成一次干净的 CapsLock 按下+抬起**（先临时抬起当前按住的修饰键，避免变成 Ctrl+CapsLock），所以走的是 Windows 原生 CapsLock 状态，所有程序都认。
- 状态读取：每 1 秒读 `GetKeyState(VK_CAPITAL)`，开关与「当前：开启（大写）/ 关闭（小写）」随之同步（切换后约 1 秒内刷新）。
- 默认快捷键 `Ctrl+Alt+C`，可在键盘映射页的 CapsLock 卡片重新录制 / 清除。
- 注意：键盘没有大小写指示灯；程序退出后，系统 CapsLock 状态保持不变。

---

## 八、设置页（v1.2 新增）

### 8.1 主题（亮色 / 暗色）

- 分段控件选择「亮色 / 暗色」，写入 `config.json` 的 `ui.theme`，**立即生效**：重新应用配色（`theme.apply`）、重建全局样式表、重建侧边栏与全部页面、托盘菜单、并重新广播所有状态，无需重启。
- 亮色：底 `#F5F5F7` / 卡片 `#FFFFFF` / 描边 `#E5E5EA` / 强调 `#0071E3`；暗色：底 `#1C1C1E` / 卡片 `#2C2C2E` / 强调 `#0A84FF`。阴影、滚动条、菜单、提示框都随主题变化。

### 8.2 语言（中文 / English / Русский）

- 分段控件选择语言，写入 `config.json` 的 `ui.language`，同样即时重建界面：侧边栏、页面标题与说明、开关说明、快捷键动作名、托盘菜单、状态文案全部来自 `i18n.py` 词典（每种语言约 200 条，`i18n.LANGS = [("zh","中文"),("en","English"),("ru","Русский")]`）。
- 俄语等长文案做了防溢出处理：分段控件按最大宽度截断（elide）并支持自定义内边距，风扇模式用短标签（Турбо / Тихий / Баланс / Авто），快捷操作改为 2 列网格，温度文案自动换行。
- 首次启动跟随默认 `zh` + `light`；选择后保存在配置中，下次启动沿用。

### 8.3 通用

- 开机自动启动（计划任务 `\CrosKeys`，最高权限免 UAC）。
- 关闭到托盘（关掉窗口不退出）。
- **亮度步进**（v1.3 新增）：分段选择 `1% / 2% / 5% / 10%`，默认 **5%**（共 21 级：0, 5, 10 … 100）。写入 `config.json` 的 `brightness.step`，立即生效；按住 F6/F7 连发时步长减半（5% → 2%，2% → 1%，1% → 1%），方便快速扫过全程。WMI 亮度接口的物理最小单位是 1%。
- 打开面板快捷键录制（`hk_open_panel`，默认未绑定）。

---

## 九、亮度快捷键卡顿修复（v1.2）

**现象**：按 F6 / F7 调亮度，有时按完过一会儿才变，连按会丢。

**根因**：

1. 所有动作共用一个单线程执行器 `Runner`，而 2.5 秒一次的 EC 轮询（风扇 / 温度 / 电池，多次 `ectool` 调用约 400 ms）也排在同一个队列里；亮度按键必须等轮询跑完才执行。
2. WMI 亮度接口本身很慢：实测 `get()` 约 **139 ms**，`set()` 约 **3–7 ms**。旧逻辑每次调亮度都先 `get()` 再 `set()`，一次按键要花 ~145 ms 以上，再叠加队列等待就更久。

**修复**：

- 新增独立的 **快速执行器 `Engine.fast`**（第二条 `Runner` 线程），只跑 `FAST_ACTIONS = {brightness_up, brightness_down, volume_up, volume_down, volume_mute}` 以及 `set_brightness` / `set_volume` / `set_mute`；EC 轮询、风扇、背光等慢动作仍走原 `runner`，互不阻塞。
- 启动时在 `fast` 线程上做一次 `_warm_fast()` 预热（初始化 WMI / Core Audio 对象），避免第一次按键还要付初始化开销。
- 亮度、音量直接以**缓存值** `self.brightness` / `self.volume` 为基准计算目标值，**不再先 get**；`set()` 失败时才回退到 `get()+重试`。
- **亮度分级（v1.3）**：单次步长由 `config.json` 的 `brightness.step` 决定（默认 5%，可选 1 / 2 / 5 / 10%，即 100 / 50 / 20 / 10 个可停档位）；按住连发时步长减半（`max(1, step // 2)`）。v1.2 及以前固定为单次 10%、连发 6%（仅 11 级），偏粗。音量步长不变（单次 8%、连发 6%）。
- 每 8 秒在后台 `_sync_brightness()` 校准一次缓存（在常规 `runner` 线程上以 `coalesce="brsync"` 提交，并带代号 `_br_gen` 校验：查询期间若有按键或滑块改动则丢弃过期结果），防止外部（如系统滑块）改了亮度导致缓存漂移，同时不再占用快速执行器。
- 触摸板重开后的背光补偿从执行线程移到独立 `threading.Timer` 线程。

**实测**（`probe\t_bright.py`，走真实低级钩子 + 安装版程序）：

| 测试项 | 结果 |
|---|---|
| 单次 F7 / F6（含 50 ms 合成按住） | 每次 **51–52 ms** 完成亮度变化（修复前 >150 ms 且受轮询排队影响） |
| 连续 5 次 F7 连发 | 5 次全部命中，0.6 秒内完成，无丢失 |
| WMI `set()` 耗时 | 3–7 ms（`get()` ~139 ms，已从热路径移除） |
| 亮度步进（v1.3，`probe\t_brightstep.py`） | 从 20% 起：步进 5% → 单次 25 / 连发 27 / 减 15；步进 2% → 22 / 23 / 18；步进 1% → 21 / 22 / 19，与公式一致，WMI 接受奇数百分比 |

---

## 十、锁屏与稳定性（v1.1 修复，v1.2 保持）

早期版本在锁屏后出现"无限弹 cmd 窗口 / 快捷键失灵 / EC 读取全部失败"，处理如下：

| 现象 | 根因 | 解决 |
|---|---|---|
| 锁屏后无限 cmd 窗口 | 失败的 ectool 调用会额外启动 3 个带控制台的诊断子进程，轮询每 2.5 秒 6 次调用 × 3 次重试，雪崩 | 删除诊断子进程；**所有** `subprocess` 统一 `CREATE_NO_WINDOW` + `stdin=DEVNULL`；轮询失败不再重试 |
| 锁屏后 `ectool` 全部 `rc=5`（空输出） | 在 CrosKeys 进程内直接调 `user32!LockWorkStation()`，即使放到线程里，之后该进程派生的所有子进程都失败，直到注销 | 改为启动独立的 `rundll32.exe user32.dll,LockWorkStation`（隐藏窗口）锁屏；实测锁屏期间与解锁后 `ectool` 全部 `rc=0` |
| 锁屏期间仍轮询 EC、钩子收到系统键 | — | 用 `WTSQuerySessionInformationW(WTSSessionInfoEx)` 的 `SessionFlags` 检测会话锁定（0=锁定，1=解锁）；锁定期间暂停轮询、忽略按键，解锁后立即重置熔断、重装钩子、刷新状态并重新应用充电设置 |
| EC 短暂不可用时疯狂重试 | — | EC 熔断器：连续失败按 4→8→16→32→60 秒退避，期间轮询直接跳过；用户主动操作可强制尝试；成功或解锁后重置 |
| 锁屏/解锁后低级钩子失效 | Windows 会话切换后钩子可能丢失 | 钩子线程异常自动重启；解锁时与每 15 秒心跳向钩子线程投递 `WM_HOOK_REINSTALL` 重装；`_watch_hook` 每秒检查线程存活 |

---

## 十一、录制 / 修改快捷键

- **键盘映射页**：每行右侧蓝色按钮显示当前绑定的物理键（如「按键 F8」），点它 → 按钮变成「请按这颗键…」→ 按一下想绑定的键即完成；`Esc` 取消。同一物理键只保留一个绑定（自动去重）。右侧下拉是动作菜单，可改成任意动作（发送某个 F 键、媒体控制、打开面板…）。动作名随语言切换。
- **控制中心 / 设备控制 / 设置页**：紧凑快捷键行点 `录制` → 按组合键（可带 Ctrl/Alt/Shift/Win）→ 立即生效；`清除` 解除绑定。控制中心里风扇循环与功能键模式两行显示为「快捷键」按钮（悬停提示完整说明）。
- 「恢复默认」（键盘映射页）→ 重新载入默认绑定并重建页面（日志与界面同步）。
- 所有修改写入 `%APPDATA%\CrosKeys\config.json`，立即生效无需重启。
- 重复触发：亮度、音量支持按住连发；其余动作单次触发。
- **配置版本 4（v1.3）**：
  - 载入旧配置（version 1/2）时自动补齐新增字段：`touchpad`、`ui.theme`（`light`）、`ui.language`（`zh`），并把 `version` 升到 3；v1.3 起再补齐 `brightness.step`（`5`）并升到 4。迁移发生时会把补齐后的配置**写回磁盘一次**，无需等用户改动设置。
  - 自动过滤已退役的 9 个快捷键绑定（`RETIRED_HOTKEYS`，见第四节），不覆盖用户其他绑定。
  - 保留 `power.charge_enabled`、`backlight`、`fan`、`bindings` 等既有设置。

配置结构（节选）：

```json
{
  "version": 4,
  "ui": { "theme": "light", "language": "zh" },
  "backlight": { "levels": [0, 20, 40, 60, 80, 100], "last": 40, "target": 40, "takeover": true },
  "brightness": { "step": 5 },
  "fan": { "mode": "auto", "manual_duty": 45, "presets": { "quiet": 25, "balanced": 40, "performance": 85 } },
  "power": { "charge_enabled": true },
  "touchpad": { "enabled": true },
  "bindings": [ "... 共 22 条：顶排 15 键 + hk_delete / hk_cycle_backlight / hk_fan_cycle / hk_capslock / hk_touchpad / hk_function_toggle / hk_open_panel ..." ]
}
```

> `backlight.target`（v1.7 新增）记录用户**期望的亮度百分比**（0–100，关闭为 0；从未设置过为 `null`），接管开启时启动即按它恢复占空比；`last` 仍只记录最近一次非零亮度，供背光键循环使用。

---

## 十二、技术实现

```
CrosKeys.exe (PyInstaller onefile, windowed, requireAdministrator)
 ├─ ui/            PySide6 界面（theme 双主题 / icons 自绘 SVG / widgets 自绘控件 / pages 5 页 / main 窗口+托盘）
 ├─ i18n.py        中 / 英 / 俄词典与 t() 取词、binding_label() 绑定名
 ├─ engine.py      WH_KEYBOARD_LL 全局低级钩子 + 动作分发 + 双执行器 Runner（fast 快速 / runner 常规）+ 自适应轮询（可见 2.5 s / 隐藏 5 s）+ 充电模式守护 + 锁屏看门狗
 ├─ session.py     WTSQuerySessionInformationW(WTSSessionInfoEx) 判断当前会话是否锁定
 ├─ keys.py        SendInput 封装、扫描码表、tap_combo/tap_key；合成事件带 dwExtraInfo 标记
 ├─ ec.py          ectool 解析（环境变量 > 系统安装 > 内置解压到 %LOCALAPPDATA%\CrosKeys\crosec）+ 封装（PWM/风扇/温度/充电/电池）+ EC 熔断退避 + crosecservice 启停 + crosec 驱动按需安装 + rundll32 锁屏
 ├─ touchpad.py    SetupAPI 枚举 HID 设备并按 UP:000D_U:0005 匹配触摸板，DIF_PROPERTYCHANGE 禁用/启用；注册表回退
 ├─ brightness.py  WMI root\wmi WmiMonitorBrightness(Methods)，用 VT_I4 VARIANT 调 IDispatch::Invoke
 ├─ audio.py       Core Audio（pycaw）：扬声器音量/静音 + 麦克风采集端点静音
 ├─ keymap.py      15 键顶排 + 全局快捷键默认表（7 个热键项，默认 22 条绑定）+ RETIRED_HOTKEYS
 ├─ config.py      JSON 配置（%APPDATA%\CrosKeys\config.json，utf-8-sig 读取，version 4 迁移、绑定补齐、写锁串行化）
 ├─ autostart.py   登录计划任务（最高权限，免 UAC）自启；失败回退 HKCU Run；冻结时自复制到 C:\Program Files\CrosKeys（不可写时退回 %LOCALAPPDATA%\Programs\CrosKeys）
 └─ diag.py        --diag / --diag-app 诊断模式（写 %APPDATA%\CrosKeys\diag*.log）
```

关键细节（踩过的坑）：

| 问题 | 解决 |
|---|---|
| 动作"发送 F11"被自己的钩子再次捕获（F11 又绑定了静音 → 无限触发/误触发） | 合成事件写入 `dwExtraInfo = 0x434B5349 ('CKSI')`，钩子看到该标记直接放行不处理 |
| `Ctrl+退格` → Delete 时物理 Ctrl 仍按着会变成 Ctrl+Delete | `tap_key(..., lift_vks=held)` 先合成 Ctrl 抬起、发 Delete、再按下 Ctrl |
| WMI 设置亮度 `WmiSetBrightness(1, 30)` 报"无效的参数" | win32com 动态分发把 int 当 VT_VARIANT 传；改为 `oleobj.Invoke(dispid, 0, DISPATCH_METHOD, 1, VARIANT(VT_I4, 1), VARIANT(VT_I4, pct))` |
| pycaw 新版 `AudioUtilities.GetSpeakers()` 返回 `AudioDevice` 而非 `IMMDevice`，`Activate` 不存在 | 优先用 `dev.EndpointVolume`，否则回退 `dev.Activate(...)` |
| EC 设备是独占的，两个进程同时调 `ectool` 会返回 `rc=5` | 执行器串行调用；亮度/音量与 EC 轮询分属两条线程，互不阻塞 |
| 模拟 Win+L 锁屏无效（Windows 忽略注入的 Win+L） | 锁屏动作启动 `rundll32.exe user32.dll,LockWorkStation` |
| 进程内调 `LockWorkStation()` 导致之后 `ectool` 子进程全部 `rc=5` | 改用独立 `rundll32` 进程锁屏（`probe\locktest.py` 验证 63/63 次 `rc=0`） |
| 锁屏后低级键盘钩子失效 | 看门狗每秒检查钩子线程 + 解锁/心跳时重装钩子 |
| 会话锁定检测结构体字段错位（解锁时也判成锁定） | `WTSINFOEX_LEVEL1` 在 `SessionState` 后有一个 4 字节填充，`SessionFlags` 才是锁定位（0 锁定 / 1 解锁），已用原始十六进制核对 |
| `tasklist` 输出是 GBK，按 UTF-8 解码崩溃 | 所有子进程 `encoding="utf-8", errors="replace"` |
| PowerShell 写的 `config.json` 带 BOM，Python 读失败 | `Config.load()` 用 `utf-8-sig` 读取 |
| 触摸板注册表开关无效 | 改用 SetupAPI PnP 禁用/启用（`probe\tp_test.py` 验证注册表无效、PnP 有效） |
| 重新启用触摸板后背光被清零 | 启用后 1.6 秒复查 PWM，被清零则写回**目标占空比** `_bl_target`（v1.2 修复等待期间用户改亮度被旧值覆盖的问题） |
| `crosecservice` 在任意按键时覆盖背光 | 程序启动时停用，退出时重新拉起；设备控制页可开关 |
| 无管理员权限下控制触摸板 | exe 清单 `requireAdministrator` + 登录计划任务（最高权限）自启，避免每次开机弹 UAC；其余功能用户态即可 |
| 亮度按键被 EC 轮询阻塞、每次先 `get()` 约 139 ms | 快速执行器 + 缓存值 + 后台 8 秒校准（见第九节） |
| 切换主题/语言后界面没变 | `reload_ui()` 先 `theme.apply()`、`i18n.set_lang()`、重设全局 QSS，再销毁重建中央控件与托盘菜单并重发状态 |
| `i18n.t("kb.key_x", key=...)` 报参数重复 | 取词函数首参改名 `_key`，`key=` 可作占位符 |
| 俄语文案撑破分段控件 / 快捷按钮 | 分段控件支持 `max_width` + 文本 elide + 自定义 `pad`；风扇模式用短标签；快捷操作 2 列网格；温度文案换行 |

---

## 十三、实测记录（2026-12-25，安装版 CrosKeys.exe v1.2）

| 测试项 | 结果 |
|---|---|
| F8 背光键 ×3 | 0 → 13107 (20%) → 26214 (40%) → 39321 (60%)，稳定不被覆盖 |
| 打字（按 A）后背光 | 保持 40% 不变（接管生效） |
| 触摸板重开后背光 | 日志 `touchpad: backlight was reset to 0, restoring 13107` → `restore ok=True ... read=13107` |
| 触摸板补偿窗口内按 F8（v1.2 边界用例） | 等待期间按 F8 开背光到 13107，1.6 秒补偿后仍为 13107，未被旧值覆盖 |
| F6 / F7 亮度（v1.2） | 每次 51–52 ms 生效（含 50 ms 合成按住）；连按 5 次 0.6 秒内全部命中（`probe\t_bright.py`） |
| 亮度缓存校准 | 每 8 秒后台同步一次，外部改亮度后缓存自动跟上 |
| F12 / 音量+ / F11 | 音量与静音开关正常（走快速执行器） |
| F10 麦克风 | muted False → True → False |
| F3 全屏 | 动作 `send:F11` 触发，未再误触 F11 的静音绑定 |
| F1 / F2 / F4 / F9 / F5 | browser_back / browser_refresh / task_view / media_play_pause / screenshot 全部触发 |
| Ctrl+退格 | `send:Delete` 触发 |
| Ctrl+Alt+F | 切换功能键模式；此后 F3 输出 `send:F3`，再按切回 |
| 锁屏键 | 经 `rundll32` 锁定成功；锁屏期间与解锁后 `ectool` 全部 `rc=0`（locktest 63/63），无多余窗口 |
| Ctrl+Alt+C | CapsLock `False → True → False`（系统 `GetKeyState` 实测） |
| Ctrl+Alt+T | 触摸板 PnP `True → False → True`（`pnp_state()` 实测） |
| 关闭 / 恢复电池充电 + 重启程序 | 配置 `power.charge_enabled=false` → 启动日志 `power: re-applied charge_enabled=False ok=True mode=idle`，EC = IDLE；改回 true 后 EC = `NORMAL (0)` |
| 主题切换（v1.2，`probe\t_ui.py`） | 设置页选暗色 → `reload_ui` 后 QSS 含 `#1C1C1E`，侧边栏与页面整体变暗；切回亮色正常 |
| 语言切换（v1.2，`probe\t_ui.py`） | 依次切到 Русский / English，侧边栏与页面文案即时更新；切回中文正常；配置最终恢复原值 |
| 恢复默认绑定（v1.2） | 键盘映射页「恢复默认」触发 `reset_bindings` → 重建页面，绑定恢复 22 条 |
| 配置迁移 | 旧版 config 载入后 `version` 升为 3，补齐 `ui.theme=light`、`ui.language=zh`、`touchpad.enabled=true`，22 条绑定，9 个退役绑定已移除 |
| 截图核对 | `probe\shot.py [输出目录] [light\|dark] [zh\|en\|ru]` 输出 `{page}_{theme}_{lang}.png`（control / keyboard / device / settings / about），已逐张核对中文亮色、中文暗色、英文亮色、俄文暗色，无溢出/截断 |
| install.ps1 | 在管理员 PowerShell 下完整跑通：复制、快捷方式、注册计划任务（登录延迟 3s / Highest / Interactive / `--minimized`）、清理旧 Run 值、启动 |
| 安装一致性 | 备份目录 `CrosKeys.exe` 与 `C:\Program Files\CrosKeys\CrosKeys.exe` SHA-256 均为 `488FE032…29331`（v1.7），47,272,198 字节，计划任务 `\CrosKeys` Running；启动日志 `ec: tool=C:\Program Files\crosec\ectool.exe`（系统版本优先） |
| 亮度步进设置（v1.3） | 设置页「通用」卡片显示「亮度步进」分段（1% / 2% / 5% / 10%，默认 5%），截图核对对齐正常；配置迁移后 `version=4`、`brightness.step=5`，既有 `ui.theme=dark`、22 条绑定与充电设置保持不变 |
| 设备提示横幅 | 控制中心顶部与关于页均显示琥珀色「仅适用于 Redrix 设备」横幅，中文亮色、俄文暗色截图核对无溢出/截断；仅文字提示，无安装或启动限制 |
| 开机自启 | 计划任务 `\CrosKeys`，`HKCU\...\Run\CrosKeys` 已删除（单入口） |
| 旧的独立背光守护 | 计划任务 `CrosKbdBacklight` 与 `C:\ProgramData\CrosKbdBacklight` 已清理 |

---

## 十四、已知限制

- **仅适用于 Google Redrix（HP Elite Dragonfly Chromebook，2022，Brya 平台）**：其他 Chromebook 的 EC PWM 通道、顶排键码、触摸板 HID ID、原厂背光服务均可能不同，本程序不保证可用。程序在「控制中心」与「关于」页显示这一提示，但不会阻止安装或运行。本说明中的键码、通道、HID 匹配结果、WMI 行为均只在这台 Redrix 上实测过。
- 低级键盘钩子无法区分内置键盘与外接键盘：外接键盘的 F1–F12 同样会触发顶排映射（需要原生 F 键时按 `Ctrl+Alt+F` 切到 F1–F12 模式）。
- 音量+ 在系统里是 CapsLock 扫描码，程序运行时被拦截为音量+；程序退出后会变回大写锁定（CoolStar 驱动的原始映射）。
- 屏幕亮度依赖 WMI（本机可用）；若换到只支持 DDC/CI 的显示器需另做适配。
- 背光只支持 EC 的 PWM 通道 `kb`（本板无 RGB 键盘灯）。
- 录制按键时请勿按 Win 组合键（Win 是修饰键，不会被当作触发键记录）。
- 触摸板开关依赖管理员权限；手动启动 exe 会弹 UAC。自启计划任务已带最高权限，不弹。
- 电池充电设置由 CrosKeys 在登录后写回 EC；EC 自身不保存该模式，若开机后未登录桌面，充电模式维持 EC 上电默认的 NORMAL。v1.7 起，程序运行期间每次重新插入充电器后由轮询守护自动恢复为已保存的模式（无需登录，也无需手动切换）。
- 重新启用触摸板瞬间背光会闪灭约 1 秒后被自动恢复（键盘栈的行为，无法阻止，只能补偿）。
- 触摸板设备名/ID 依机型而定：代码按 HID 用途页 `UP:000D_U:0005` 匹配，本机匹配到 `HID\ELAN2703&COL02\...`。
- 主题 / 语言切换会重建整个窗口（侧边栏、页面、托盘图标菜单），正在拖动的滑块或展开的下拉菜单会被关闭；这是预期行为。
- 俄语 / 英语为完整翻译，但个别系统术语（如 EC、PWM、HID、Core Audio）保留英文原词。

---

## 十五、代码审查与效率优化（v1.3 修订，2026-12-25）

对 `croskeys\` 全部源码做了一次静态审查 + 逐文件走读 + 回归实测（`probe\t_unit.py` 新增 30 余项单元检查，全部通过）。

**修复的缺陷**

| 问题 | 修复 |
|---|---|
| `Brightness` / `Audio` / `Mic` 缓存 COM 接口在 `runner` 与 `fast` 两条线程间共用（跨线程调用 COM 可能失败或卡死） | 改为 `threading.local()` 按线程缓存，各自 `CoInitialize` |
| 后台亮度校准 `_sync_brightness()` 原来跑在快速执行器上，一次 WMI `get()`（约 139 ms）会卡住紧随其后的亮度/音量按键 | 改到常规 `runner` 线程，并加 `_br_gen` 代号：校准期间用户改过亮度则丢弃旧结果 |
| 旧配置里的 `top_labels` 被原样拷回并在迁移写盘时永久保留 | 载入时跳过 `_RETIRED_KEYS`，存在即视为需迁移并重写文件；实测本机旧配置的 `top_labels` 已被清除 |
| `bindings` 为空数组时覆盖了默认绑定 | 仅在保存值为非空列表时合并，空/损坏回退默认 22 条 |
| UI 连续快速切换 CapsLock 时，两次排队各点一次导致最终状态错误 | `set_capslock()` 合并排队（`coalesce="caps"`），执行时重读系统真实状态，只在需要时点一次 |
| 功能键模式切换逻辑在三处重复实现（钩子、设置页、设备控制页）且各自写配置 | 统一为 `Engine.set_function_mode()`（同值不写盘，发 `function_mode` 状态） |
| 键盘映射页改了绑定后顶部键帽不刷新 | `KeyboardPage.refresh("bindings")` 同时刷新 `self.rows` |
| 关于页的组件状态不会随运行状态更新 | `on_state` 响应 `ec / lock / fan / brightness`，并按状态签名去重，避免每次轮询重绘 |
| `action_label("send:F1")` 永远走 "发送 F1 键" 分支（`name in VK_NAMES.values()` 比较的是元组） | 新增 `VK_NAME_SET` 名称集合 |
| `VK_NAMES` 中浏览器键 0xA6–0xAC 的命名整体错位（后退/前进显示成主页/停止） | 按 Win32 定义更正为 Back 0xA6 / Forward 0xA7 / Refresh 0xA8 / Stop 0xA9 / Search 0xAA / Favorites 0xAB / Home 0xAC |
| 工作线程与界面同时保存配置可能争用同一个 `.tmp` 文件 | `Config.save()` 加模块级写锁；`app.log` 改为常开句柄 + 写入量超过 1 MB 时自动轮转 `app.log.1`（原实现只在首次打开时检查大小） |

**清理的无用代码**

- 删除过期开发脚本 `croskeys\install.py`、`keymap.DEFAULT_TOP_ROW_LABELS`、`keys.MOD_VKS / MOD_RIGHT_VK / MODIFIER_VK_SET`、`ec.fan_set_rpm / failure_streak`、`session.is_locked`、`widgets.vbox` 与 `"primary"` 按钮样式、`QPointF` 等未使用导入。
- `ui\icons.py` 删除 21 个未被引用的自绘图标（保留 28 个，全部有引用）。
- `config.py` 移除未使用的 `_dirty` 标记，`_SECTIONS` 统一用于分段合并；`Runner` 增加 `stop()`，`Engine.stop()` 不再直接操作线程私有字段。
- `set_function_mode()` 的配置写盘改为投递到 `runner` 线程（`coalesce="cfgsave"`），钩子回调里不再做磁盘 I/O；`Config.load()` 对 `version` 字段做容错解析（非法值按 0 处理并迁移）。
- 热路径小整理：`SEND_PREFIX` 只算一次长度、`TAP_ACTIONS` 查表替代分支、移除 `run_action` 内的局部 import、`Segmented` 宽度缓存、`action_label` 去掉无用分支。

**效率优化**

| 项目 | 优化前 → 后 |
|---|---|
| 每次 EC 轮询（v1.3 时每 2.5 s；v1.7 再降频，见第十九节）的 `ectool` 调用 | 每次查 `pwmgetnumfans` + 温度 + 电池 + 充电模式；现在 `fan_count()` 首次成功后缓存（每轮少 1 次进程启动），温度与电池/充电模式按奇偶轮交替（各 5 s 一次，每轮少 2 次） |
| 执行器队列 | `list.pop(0)` 的 O(n) 改为 `collections.deque.popleft()`；合并键用 `_pending` 集合去重，排队期间重复提交不再产生空占位；异常统一交给 `Engine._log_exc` 单行记录（不再向无控制台的 exe 打 traceback） |
| 配置写盘 | `set_backlight()` 仅在 `last` 实际变化时保存；`set_volume()` 去掉无用参数；`fan_count` 缓存减少进程创建 |
| 日志 | 原来每条日志 `open/close` 一次文件；现在常开 + 每行 flush + 1 MB 轮转 + 线程锁 |
| 打包 | `CrosKeys.spec` 设 `optimize=1`，去除 docstring 与 assert，体积 46,975,691 → 46,970,364 字节 |

**回归结果（本机，安装版 v1.3 修订）**

| 测试 | 结果 |
|---|---|
| `probe\t_unit.py`（Runner 顺序/合并/异常/停止、配置迁移与并发保存、键名表、`assign_chord`、`fan_count` 缓存、`set_function_mode`、CapsLock 合并、轮询交替、日志轮转） | 全部 PASS |
| `probe\t_brightstep.py` | 步进 5% → 25 / 27 / 15；2% → 22 / 23 / 18；1% → 21 / 22 / 19，亮度已还原 |
| `probe\t_ui.py` | 主题/语言切换、恢复默认绑定、页面重建全部正常，配置恢复原值 |
| `probe\shot.py`（light/zh、dark/ru 共 10 张） | 无溢出、无截断，关于页四项状态全部「已连接/可用」 |
| `probe\functest2.py`（对安装版发真实按键） | Ctrl+Alt+C 大小写 `False→True→False`；Ctrl+Alt+T 触摸板 `True→False→True`；F8 背光 `37%→40%`，触摸板重开后 1.6 s 自动恢复 `26214` |
| 安装与状态 | 新 exe SHA-256 `1512dea5…3bcac6`，46,970,364 字节，备份与安装位置一致；计划任务 `\CrosKeys` Running；启动日志 `hook installed: True`、`stopped crosecservice=True`；背光 PWM `24253`（37%）；充电 `IDLE`；配置 `version=4`、`brightness.step=5`、无 `top_labels`、22 条绑定 |

---

## 十六、触摸屏适配（v1.4，2026-12-25）

本机（HP Elite Dragonfly Chromebook，Redrix）带触摸屏，v1.4 针对手指操作做了整套适配：

| 项目 | v1.3 及以前 | v1.4 |
|---|---|---|
| 页面滚动 | 只能用鼠标滚轮 / 右侧细滚动条，手指拖动无反应 | 每个页面滚动区启用 `QScroller` 触摸手势：单指拖动即可滚动，松手带惯性减速（与手机一致）；滚动条加宽到 14px、滑块最小 48px，方便按住拖 |
| 滑块（背光 / 亮度 / 音量 / 手动风扇） | 高 30px，触屏上拖动会被页面滚动抢走 | 高 42px、轨道 8px、圆点 28px；滑块自身接收并消费触摸事件（`WA_AcceptTouchEvents` + `touchEvent`），手指按住圆点或轨道任意位置拖动都直接改值，页面不会跟着滚 |
| 开关 ToggleSwitch | 51×31 | 60×38，绘制改为按控件尺寸自适应 |
| 分段控件 Segmented | 高 32px | 高 40px，圆角与字号同步放大 |
| 按钮 | 小号 28px / 常规 32px | 小号 34px / 常规 38px，左右内边距加大；背光档位按钮、静音按钮（40×40）同步放大 |
| 侧边栏导航 | 高 36px | 高 46px，图标 20px、字号 14px |
| 动作下拉菜单 | 47 项一字排开，超出屏幕高度，触屏上要反复点上下箭头 | 拆成「不执行任何操作」+ 7 个分类子菜单（音量 / 亮度与背光 / 媒体与麦克风 / 系统 / 风扇 / 浏览器 / 发送按键），每项行高约 40px；当前动作所在分类的标题后直接显示当前动作名（如「亮度与背光 · 屏幕亮度 +」） |
| 菜单 / 提示 | 菜单项内边距 6px | 菜单项内边距 10px、字号 13.5px，子菜单箭头加宽 |
| 键盘按键录制 | 合成按键不受影响 | 触摸屏点「录制 / 清除」按钮与鼠标一致（触摸点击由 Qt 合成鼠标事件处理） |

**触摸自动化测试**（`probe\t_touch.py`，用 `QTest.touchEvent` 模拟真实触摸点，无需管理员、不碰硬件，全部通过）：

| 测试项 | 结果 |
|---|---|
| 5 个页面的滚动区均已挂接触摸手势（`WA_AcceptTouchEvents` + `QScroller.hasScroller`） | 通过 |
| 在键盘映射页卡片上用单指上滑 / 下滑 | 滚动条 0 → 461 → 45，带惯性且方向正确 |
| 手指按住背光滑块从 20% 拖到 80% | 值变为 80，收到 2 次 `valueChanged`，页面滚动位置保持 0（不误触翻页） |
| 手指点按 ToggleSwitch | 状态翻转 |
| 触摸目标尺寸 | Toggle 60×38、滑块高 42、分段高 40、按钮 34/38、导航 46，控制中心无小于 34px 的可见按钮 |
| 动作菜单结构 | 顶层 9 项（1 个「不执行」+ 7 个分类 + 分隔线），「亮度与背光 · 屏幕亮度 +」显示当前动作，发送按键子菜单 20 项，触发子菜单项能正确回调 |
| 手指点按侧边栏 5 个导航项 | 逐一切换页面成功 |

**v1.4 构建与安装**：`CrosKeys.exe` 46,972,257 字节，SHA-256 `9a87ede785d1c013c084131f51db5d198a184066045ba318b465cb5f40595a65`；已安装并启动，计划任务 `\CrosKeys` Running；中 / 英 / 俄三套 15 张截图已重新渲染核对，放大控件后无溢出、无截断。

---

## 十七、v1.5：滚动性能与内置 crosec（2026-12-26）

### 17.1 滑动卡顿：根因与修复

**根因**：每张卡片 `Card` 都挂了 `QGraphicsDropShadowEffect(blur=26)`。这是 Qt 的**软件高斯模糊**，不是 GPU 阴影；本机屏幕 2256×1504、系统缩放 200%（`devicePixelRatio=2.0`），每次滚动重绘都要把每张卡片重新渲染成位图再做 26px 模糊，单帧耗时 40–85 ms，惯性滚动只能跑到 12–17 帧。

| 页面 | 修复前（整窗重绘） | 修复后（整窗重绘） |
|---|---|---|
| 控制中心 | 60.8 ms / 17 fps | 10.8 ms / 94 fps |
| 键盘映射 | 84.5 ms / 12 fps | 10.5 ms / 95 fps |
| 设备控制 | 59.3 ms / 16 fps | 10.7 ms / 95 fps |
| 设置 | 40.7 ms / 25 fps | 9.1 ms / 111 fps |

（`probe\bench_scroll.py` 逐页强制重绘 25 帧取中位数；实际滚动只重绘露出的条带，比整窗更轻。）

**改动**

| 改动 | 说明 |
|---|---|
| 去掉卡片阴影 | `Card` 改为平面卡片 + 1px 细边框（Apple 分组列表风格），删除 `theme.shadow()` 与 `QGraphicsDropShadowEffect`、`SHADOW_ALPHA`。仅此一项 60–85 ms → 13–14 ms |
| 字体缓存 | `theme.font()` 原来每次调用都新建 `QFont` 并重新解析字体族；自绘控件在 `paintEvent` 里每帧调用，改为按 `(size, weight, spacing)` 缓存（`QFont` 隐式共享，只读安全），整窗重绘再降到约 10 ms |
| 惯性定时器锁 60 帧 | `Page` 里给 `QScroller` 显式设置 `ScrollMetric.FrameRate = Fps60`，避免平台默认值偏低 |
| 空闲重绘去重 | 侧边栏 EC 状态只在状态变化时重设样式；风扇 / 温度 / 亮度 / 音量 / 电池等每 2.5–5 秒刷新的文字用 `_set_text()` 跳过相同文本，不再触发无意义重绘 |
| 清理 | 移除不再使用的 `QColor` 导入、`SHADOW_ALPHA` 主题项 |

**惯性实测**（`probe\bench_flick.py`，键盘映射页模拟快滑）：惯性阶段 54 次滚动更新，频率 62.5 Hz，间隔中位数 16.0 ms、P90 16.7 ms，稳定 60 帧。

### 17.2 内置 CoolStar crosec 2.0.7（ectool / crosecservice / 驱动）

`vendor\crosec\` 内置了 CoolStar `crosec.2.0.7` 的文件（与 `coolstar/driverinstallers` 仓库 `crosec/` 逐字节一致，本机 `C:\Program Files\crosec\` 里的同名文件哈希完全相同）：

| 文件 | 大小 | SHA-256 |
|---|---|---|
| `ectool.exe` | 190,976 | `92e89ce36be3ba65bade8b7c873f27570899e51ea4b1df53b47475d29a510367` |
| `crosecservice.exe` | 17,920 | `aa70fc0e3bcfd03ad53d0e5442dbd5a9fad46e1e2e5975c13f84186e35fde709` |
| `drivers\*.inf/.sys/.cat` | 7 套共 336,805 | crosecbus、croseccodec、croseci2c、crosectypec、crosecvivaldi、croskblight、crossensors（CoolStar 签名驱动包） |

PyInstaller 把这些文件打进 onefile exe 的 `crosec\` 目录。运行时解析顺序：

1. 环境变量 `CROSKEYS_CROSEC_DIR` 指定的目录（调试 / 测试用）
2. 系统安装的 `C:\Program Files\crosec\`（**优先**，将来用户手动升级 crosec 后仍用新版本）
3. 内置副本：onefile 每次启动都会解压到临时目录，所以内置文件只解压一次到 `%LOCALAPPDATA%\CrosKeys\crosec\`（大小 + SHA-256 校验，内容变了才重写），`ectool` 从固定路径启动，`crosecservice` 退出后也能继续常驻

**缺少驱动时自动安装**：启动时在常规执行器线程里检查——若 `C:\Windows\System32\drivers\crosecbus.sys` 不存在且注册表存在 `ACPI\GOOG0004` 设备，则执行 `pnputil /add-driver "<解压目录>\drivers\*.inf" /install`（程序本身以管理员运行），随后重置熔断器并等待 1.5 秒让 PnP 启动设备；系统已安装 crosec 时这一步只做一次 `os.path.isfile()` 检查。

**冻结版实测**：临时把系统 `C:\Program Files\crosec\ectool.exe` 改名隐藏后运行 `dist\CrosKeys.exe --diag`：`diag.log` 记录 `ectool=C:\Users\Administrator\AppData\Local\CrosKeys\crosec\ectool.exe`，`kb_get`、`kb_set` 及 7 种启动方式全部 `rc=0`；缓存文件 SHA-256 与内置一致。恢复系统文件后正常启动日志显示 `ec: tool=C:\Program Files\crosec\ectool.exe`。

### 17.3 开箱即用：Python 与依赖全部在 exe 内

`CrosKeys.exe` 是 PyInstaller onefile，构建产物经 `Analysis-00.toc` 核对已包含：

- `python313.dll`、`python3.dll`、`base_library.zip`（Python 3.13 运行时）
- `PySide6\Qt6Core.dll`、`Qt6Gui.dll`、`Qt6Widgets.dll`、`Qt6Svg.dll` 等 Qt 库，以及 `comtypes`、`pycaw`、`win32com`（pywin32）纯 Python 包
- `VCRUNTIME140.dll`、`VCRUNTIME140_1.dll`、`MSVCP140.dll` 等 VC++ 运行库

因此全新 Windows 11 **不需要**安装 Python、pip、VC++ 运行库、ectool 或 CoolStar crosec 安装包；安装 zip 仍只有 `CrosKeys.exe` + `install.ps1` + 说明 + 许可证。唯一前提是 Windows 11 本身以及触摸板 / 音频等 CoolStar 基础驱动（那是操作系统能正常使用的前提，不属于本程序运行环境）。

### 17.4 回归与交付

| 测试 | 结果 |
|---|---|
| `probe\t_unit.py`（含新增：内置 ectool / crosecservice / 7 个驱动包存在、环境变量覆盖、系统缺失时回退内置、冻结模式解压到缓存且二次复用、内容变化刷新、驱动检测） | 全部 PASS |
| `probe\t_touch.py`（含新增：5 页滚动区 `FrameRate=Fps60`、字体缓存命中） | 全部 PASS |
| `probe\t_ui.py` | 主题 / 语言切换、恢复默认绑定正常，配置恢复原值 |
| `probe\bench_scroll.py` / `bench_flick.py` | 见 17.1 |
| `probe\shot.py`（light/zh、light/en、dark/ru 共 15 张） | 已重新渲染替换仓库截图，无溢出、无截断；关于页与侧边栏显示 1.5 |
| i18n 审计 | 213 个键 × 中 / 英 / 俄 三语完全一致，无缺失 / 多余 |
| 静态审计（未用导入 / 未引用定义） | 无未用导入；仅剩 Qt 事件回调等按约定实现的方法 |
| 安装 | `install.ps1` 跑通，`%LOCALAPPDATA%\Programs\CrosKeys\CrosKeys.exe` 与备份均为 `276E7197…5BC434`（47,264,521 字节）；计划任务 `\CrosKeys` Running；日志 `ec: tool=C:\Program Files\crosec\ectool.exe`、`hook installed: True`、`takeover backlight: stopped crosecservice=True` |

**v1.5 构建**：`CrosKeys.exe` 47,264,521 字节，SHA-256 `276e71970b574f207075eec06794b691bc7ab0c48ec8ef409c91151c0f5bc434`；`CrosKeys-v1.5.zip` 见 Release 说明中的哈希。

---

## 十八、v1.6：背光接管守护、缺陷修复与效率优化（2026-12-26）

### 18.1 背光「设好又自己亮」的根因

用户反馈：把键盘背光调到关闭（或某个亮度）后，过一会儿又会自己亮起来。

实测定位：

1. 系统里存在 `C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup\crosecservice.lnk`（CoolStar crosec 安装包创建），每次登录由资源管理器启动原厂背光服务 `crosecservice.exe`。
2. CrosKeys 的计划任务在登录后 3 秒启动；onefile 首次解压需要时间，接管逻辑只在 `start()` 里停用一次 `crosecservice`。日志显示 `takeover backlight: stopped crosecservice=True` 的同一秒，`crosecservice.exe` 又被启动项拉起（父进程 explorer.exe），之后整个会话一直存活。
3. 该服务监听键盘 HID 设备，任意按键会把 EC 背光 PWM 淡入到 100%，闲置约 4 秒后淡出。实测：服务存活时按一下 F15，`pwmgetduty kb` 从 0 → 65535 → 约 4 秒后回 0；结束 `crosecservice.exe` 后再按 F15，占空比保持 0。这就是「设置关闭后过一段时间（下次打字时）又亮」的原因。
4. 另外，若其它进程或固件改动了 EC 占空比，v1.5 的轮询只会把新值读进界面，不会恢复用户设定值。

### 18.2 修复

| 改动 | 说明 |
|---|---|
| 后台守护 | `_watch_hook` 每秒检查一次：接管开启且 `crosecservice.exe` 存活时立刻结束它并记日志 `takeover backlight: crosecservice reappeared (watchdog), stopped=True`，随后在 EC 执行器上把占空比恢复为 `_bl_target` |
| 快速进程检测 | `ec.py` 新增 Toolhelp32 枚举（`CreateToolhelp32Snapshot` / `Process32FirstW/NextW`）与 `OpenProcess + TerminateProcess`，不再为每次检查派生 `tasklist` / `taskkill` 子进程；仅在 `OpenProcess` 失败时回退 `taskkill` |
| 轮询防漂移 | `_poll_fans` 读到的 `kb` 占空比与 `_bl_target` 相差超过 200 且接管开启时，写回目标值并记日志；解锁后的 `refresh_all` 同样恢复 |
| 接管开关统一入口 | `Engine.set_takeover(on)`：写配置、在 EC 执行器上停用或启动服务；开启时立即停用并恢复目标亮度；设备页开关改调它（原先直接提交 `ec.crosec_stop`，不恢复亮度、不写日志） |
| 文案 | 三语 `dev.takeover_desc` 补充「后台持续守护，原厂服务被开机启动项重新拉起时会再次停用」 |

### 18.3 顺带修复的缺陷

| 问题 | 根因 | 修复 |
|---|---|---|
| 录制按键时点另一行「录制」，旧行按钮永久停在「请按键」且禁用；录制中切换主题 / 语言会保留指向已销毁控件的回调 | `start_capture` 直接覆盖回调，旧控件收不到取消通知 | `start_capture` 替换回调前、`cancel_capture` 时都以 `None` 通知旧回调；`reload_ui` 重建界面前先 `cancel_capture()` |
| 录制结束后长按的自动重复会触发该键原有绑定（例如录 F1 时触发「后退」） | 录制只吞掉首个 keydown，后续 repeat / up 走正常分发 | 录制成功时把该键写入 `_swallowed`，吞掉重复与抬起；录制态下 keyup 不再吞掉，避免开始录制前已按住的键卡住 |
| 控制中心切换风扇模式时界面卡顿 | `set_fan_mode` 在 UI 线程同步派生 `ectool` 并等待 | 改为提交到 EC 执行器（`coalesce="fan_mode"`） |
| 开机自启设置失败时开关仍显示开启 | `_auto` 忽略 `autostart.set_enabled()` 返回值 | 失败时回退开关状态并加 `_syncing` 防递归 |
| 配置并发保存可能读到半更新字典 | `json.dump(dict(self))` 期间其他线程修改嵌套字典 | 保存前在锁内 `copy.deepcopy` 快照 |
| 触摸屏测试触碰真实 EC 导致滑块用例偶发失败 | `t_touch.py` 用真实 `Engine`，异步 `set_backlight` 会写 EC 并回读覆盖滑块值 | 测试中置 `engine.available["ec"] = False`，纯 UI 验证 |

### 18.4 效率优化

| 改动 | 说明 |
|---|---|
| 进程检查不再派生子进程 | 原先 `crosec_running()` / `crosec_stop()` 每次 `tasklist` + `taskkill`（约 30–80 ms 且两个进程）；现为一次 Toolhelp 快照（约 0.2 ms）+ `TerminateProcess` |
| 键盘映射行去重 | `HotkeyRow.refresh()` 只在和弦签名变化时重建 KeyCap 子控件 |
| 设备页背光档位样式去重 | 百分比未变时不再重设 6 个档位按钮样式表 |
| 控制中心文本去重 | 风扇模式说明、手动占空比百分比改用 `_set_text` |
| 双 `engine.stop()` | `stop()` 增加幂等保护，退出时不再重复 `crosec_start` |

### 18.5 验证与交付

| 测试 | 结果 |
|---|---|
| `probe\t_unit.py`（新增：Toolhelp 枚举自身进程 / 不存在进程、`crosec_running` 一致、`crosec_stop` 空操作、录制切换 / 取消回调、录制 keyup 放行与重复吞掉、接管开关启停服务、守护杀掉重新出现的服务且关闭接管时不动作、EC 漂移恢复与轮询恢复） | 全部 PASS |
| `probe\t_touch.py`（新增：测试不访问真实 EC；5 页 60 帧滚动、字体缓存等原检查） | 全部 PASS |
| `probe\t_ui.py` | 主题 / 语言切换、恢复默认绑定正常 |
| 实机守护验证 | 安装 v1.6 后启动，`crosecservice` 未运行；手动拉起 `crosecservice.exe` 并在 0.3 秒后按 F15：1 秒内被守护结束，`pwmgetduty kb` 始终保持目标值 6554；外部把占空比改为 0 后 2.5 秒内自动恢复到 6554；日志记录 `reappeared (watchdog)` 与 `EC duty 0 != target 6554, restored` |
| 截图 | 重新渲染 15 张（zh / en 亮色、ru 暗色），关于页与侧边栏显示 1.6，接管说明文案完整显示 |
| i18n / 静态审计 | 213 个键 × 三语一致；无未用导入 |
| 安装 | `install.ps1` 安装成功，安装目录（`C:\Program Files\CrosKeys`）与备份均为 `D3DE0395…36162`（47,267,377 字节）；计划任务 `\CrosKeys` Running；停止后重新通过计划任务启动，日志 `takeover backlight: stopped crosecservice=True` |

**v1.6 构建**：`CrosKeys.exe` 47,267,377 字节，SHA-256 `d3de03950380bc35e9215bfccba59768451175edab657dc1178e25e77ec36162`；`CrosKeys-v1.6.zip` 见 Release 说明中的哈希。

### 18.6 安装位置调整（Program Files）

| 改动 | 说明 |
|---|---|
| `install.ps1` | 安装目录由 `%LOCALAPPDATA%\Programs\CrosKeys` 改为 `C:\Program Files\CrosKeys`，安装时自动删除旧的用户目录副本；开始菜单快捷方式与计划任务均指向新路径 |
| `autostart.py` | 「开机自动启动」的自复制目标改为 `C:\Program Files\CrosKeys`（已在该目录运行时不再复制，也不会把任务改回用户目录）；Program Files 不可写时回退 `%LOCALAPPDATA%\Programs\CrosKeys` |
| 重复实例静默退出 | 以 `--minimized`（计划任务）启动且已有实例在运行时直接退出，不再弹出模态提示框（原先会在后台残留一个等待点击的重复进程） |

验证：`t_unit.py` 新增 autostart 候选目录顺序、已安装不复制、复制到 Program Files、不可写时回退用户目录四项检查，全部 PASS；`install.ps1` 安装后进程、计划任务操作与快捷方式均为 `C:\Program Files\CrosKeys\CrosKeys.exe`，旧 `%LOCALAPPDATA%\Programs\CrosKeys` 已删除，安装文件哈希 `D3DE0395…36162` 与备份一致。

---

## 十九、v1.7：充电状态重插拔恢复、后台资源优化与背光目标持久化（2026-12-28）

### 19.1 重新插拔充电器后保留充电设置

**现象**：在系统运行期间把充电线拔下再插回，设备控制页的「电池充电」开关仍显示关闭，但 EC 已经恢复充电——`ectool chargecontrol` 回到 `normal`。

**根因**：EC 固件在适配器接入（AC 上电事件）时会把 `chargecontrol` 复位为默认的 `normal`。v1.6 只在启动、解锁（`apply_saved_power`）和用户拨动开关时写一次模式，运行期间没有任何校正，所以一插拔就丢失。

**修复**（`engine.py`）：

| 改动 | 说明 |
|---|---|
| 充电模式守护 | `_poll_power(check_mode=True)` 读取 `battery_info()` 的 AC 标志与 `charge_mode(force=False)`；若当前模式与期望不一致（`charge_enabled=false` 期望 `idle`，`true` 期望 `normal`）且没有正在进行的开关操作，调用 `_restore_charge()` 写回期望模式并回读确认，日志 `power: charge mode was normal, restored idle ok=True mode=idle` |
| AC 变化立即检查 | 记录上次 AC 状态 `_ac_last`，插拔瞬间（`power: AC plugged` / `power: AC unplugged`）不等待奇偶轮次，强制立即比对一次模式 |
| 防竞态 | `_charge_busy` 在 `set_charge()` / `apply_saved_power()` 开始处置位、在 `_apply_charge()` 的 `finally` 中清除；守护看到忙标志时跳过本轮，避免与用户拨动开关互相覆盖 |
| 文案 | 三语 `dev.ch_desc` 补充「以及重新插拔充电器后都会由 CrosKeys 自动重新应用」 |

### 19.2 后台资源优化

| 改动 | 说明 |
|---|---|
| 轮询分级（`POLL_MS_VISIBLE=2500` / `POLL_MS_HIDDEN=5000`） | 窗口隐藏到托盘时定时器间隔改为 5 秒，且每轮**只**读背光占空比（`pwmgetduty kb`）与电池信息（`battery`），不再读风扇转速、温度、占空比；每 2 轮（10 秒）或关闭充电时每轮额外读一次 `chargecontrol` 做模式守护 |
| 可见时轮询精简 | 窗口显示时 2.5 秒一轮：每轮读转速 + 背光占空比，每 2 轮读电池/充电模式，每 4 轮读风扇占空比 + 温度 |
| 页面懒加载（`ui/main.py` `_PageMap`） | 启动时只创建控制中心，键盘映射 / 设备控制 / 设置 / 关于在首次进入时才构建；新页面创建时用 `STATE_KEYS` 当前值回填，不显示空白 |
| 隐藏时状态合并 | 窗口不可见时轮询结果先存入 `_dirty` 集合（同键只留一个），`showEvent` 时统一分发到页面；`hideEvent` / `showEvent` 调用 `engine.set_ui_visible()` 切换轮询档位，显示时立即补一次风扇与亮度同步 |
| 亮度后台校准降频 | `_watch_hook` 中的亮度校准由固定 8 秒改为可见 15 秒（`BR_SYNC_VISIBLE`）/ 隐藏 60 秒（`BR_SYNC_HIDDEN`） |
| 切换即时刷新 | `set_fan_mode` / `set_fan_duty_manual` 执行后主动调用 `_refresh_fan_duties()`，不必等下一轮 4 拍才更新界面 |
| 构建瘦身 | `CrosKeys.spec` 排除 `numpy`：comtypes 的 `_npsupport.py` 会把 numpy 2.5.5 整包拖进构建，exe 从 47.27 MB 膨胀到 59.41 MB；排除后为 47,272,198 字节，归档条目与 v1.6 相同（207 项），仅 `PYZ.pyz` 变化 |

### 19.3 背光目标持久化

实机发现：启动瞬间 `crosecservice` 被停用的过程中 EC 的 `kb` 占空比会瞬时读到 0，`refresh_all` 把 `_bl_target` 记成 0，之后程序不断把用户设定的亮度「恢复」成 0（日志 `backlight: EC duty 6554 != target 0, restored ... read=0`）。

- `config.json` 新增 `backlight.target`（0–100 的期望亮度，未设置过为 `null`；`set_backlight()` 每次写入，含 0，同时仅在大于 0 时更新 `last`，一次写盘完成）。
- `Engine.__init__` 在接管开启且 `target` 合法时直接以 `ec.pct_to_duty(target)` 初始化 `_bl_target`，不再依赖启动瞬间的 EC 读数。
- 关闭接管时忽略 `target`，保持原厂行为。

### 19.4 验证与交付

| 测试 | 结果 |
|---|---|
| `probe\t_unit.py`（90 项，连续 3 次运行） | 全部 PASS。新增：可见轮询节奏（第 1 拍转速 + 背光、第 2 拍电池 + 充电模式、第 3 拍无温度/电池、第 4 拍占空比 + 温度 + 电池）、隐藏轮询（仅背光 + 电池，第 2 拍加 `chargecontrol`，关闭充电时每拍检查）、隐藏间隔更长、`set_ui_visible` 切换间隔；充电守护（EC 复位后恢复 `idle`、模式一致时不动作、AC 插入强制检查、AC 变化无需模式轮询也恢复、忙时跳过、`apply_saved_power` 恢复、`set_charge` 清忙标志）；背光目标（保存值恢复、EC 读 0 时仍按保存值恢复、`set_backlight(0)` 持久化 `target` 并保留 `last`、`set_backlight(45)` 同时更新两者、关闭接管时忽略） |
| `probe\t_touch.py` | 全部 PASS。新增：启动时仅构建控制中心（`pages == {"control"}`）、隐藏时后台轮询变慢、隐藏时页面更新延后、显示时补发延迟更新、可见时立即更新 |
| `probe\t_ui.py` | 主题 / 语言切换、恢复默认绑定正常；`new_page_objects=True`，重置后 `page rebuilt=True current=keyboard bindings=22` |
| 实机充电守护 | 对安装版执行外部 `ectool.exe chargecontrol normal` 模拟 EC 复位：下一轮轮询即恢复 `idle`，实测 **2.2 秒**（会话锁定期间 4.5 秒，解锁后恢复）；日志 `power: charge mode was normal, restored idle ok=True mode=idle` |
| 实机后台占用 | 安装版隐藏到托盘 10 秒内仅派生 5 个 `ectool` 进程（约 30 次/分钟；v1.6 可见轮询约 35 次/2.5 秒 ≈ 840 次/分钟）；累计 CPU 时间 0.14 秒；30 秒隐藏期 `ectool` 调用计数 15 次（`pwmgetduty,battery` ×3 + `chargecontrol` ×3），可见 10 秒 16 次 |
| 截图 | 15 张重新渲染（zh / en 亮色、ru 暗色），关于页与侧边栏显示 1.7，设备页显示 10% 背光 |
| i18n / 静态审计 | 213 个键 × 三语一致；无未用导入 |
| 安装 | `install.ps1` 安装到 `C:\Program Files\CrosKeys`，安装目录与备份均为 `488FE032…29331`（47,272,198 字节）；计划任务 `\CrosKeys` Running |

**v1.7 构建**：`CrosKeys.exe` 47,272,198 字节，SHA-256 `488fe032d4061805602676ce795e3ec7999200748706a478d365c28b7b129331`；`CrosKeys-v1.7.zip` 见 Release 说明中的哈希。
