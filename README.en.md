# CrosKeys

Make the Chromebook keyboard actually usable on Windows 11 — a small, native-feeling control center.

[简体中文](README.md) | **English** | [Русский](README.ru.md)

> [!IMPORTANT]
> **Only for Google Redrix (HP Elite Dragonfly 13.5" Chromebook, 2022, Brya platform, 12th-gen Intel).**
> Other Chromebook models use a different EC, top-row key codes and touchpad hardware, so this app is not guaranteed to work there. The app only shows a notice in its UI; it does not block installation or startup.

---

## What it solves

After installing Windows on a Chromebook, the 15 top-row keys are reported as F1–F12 / CapsLock / Win+L instead of matching their printed icons, the factory service keeps overriding keyboard backlight, and there is no handy way to control fans, the touchpad or battery charging. CrosKeys sits in the system tray, takes all of that over and gives you one clean window in Chinese / English / Russian.

## Features

- **Remaps the 15 top-row keys**: Back, Refresh, Fullscreen, Task view, Screenshot, brightness ±, keyboard backlight, Play/Pause, mic mute, mute, volume ±, lock screen — every key can be re-recorded
- **Media keys ⇄ F1–F12 mode** with one hotkey (default `Ctrl+Alt+F`)
- **Keyboard backlight**: 0–100% stepless slider, the backlight key cycles 0 / 20 / 40 / 60 / 80 / 100%; takes over the factory auto-backlight and keeps it stopped in the background (if the Startup folder launches it again it is stopped again), so the level you set is never lit up again by key presses; the level is also restored after a restart
- **Screen brightness**: step 1% / 2% / 5% / 10%, halved while holding the key
- **Fan**: Auto / Quiet / Balanced / Performance / Manual, live RPM, duty cycle and temperatures
- **Volume / mic mute / media playback**
- **CapsLock toggle, touchpad on/off, battery charging on/off** (remembered across reboots; the EC resets the charge mode when the charger is replugged and CrosKeys puts your setting back within seconds)
- **Touchscreen ready**: finger-drag pages with smooth 60 fps kinetic scrolling, sliders follow your finger without scrolling the page, buttons / switches / segmented controls are finger-sized, and the action menu is grouped into categories
- **Works out of the box**: the Python runtime, PySide6 and all other dependencies, CoolStar `ectool` / `crosecservice` and the crosec driver packages are bundled inside the exe — a fresh Windows install needs no Python, no separate ectool and no VC++ runtime
- **Light / dark theme, 中文 / English / Русский UI**, switched live
- **Light in the background**: polling slows down and display-only queries are skipped while the panel is hidden in the tray, pages are built on demand, so the resident footprint stays small
- Starts with Windows (scheduled task, highest privileges, no UAC prompt); closing the window minimizes to the tray

## Screenshots

| Control Center | Key Mapping |
|---|---|
| ![Control Center](docs/screenshots/control_en.png) | ![Key Mapping](docs/screenshots/keyboard_en.png) |
| **Devices** | **Settings** |
| ![Devices](docs/screenshots/device_en.png) | ![Settings](docs/screenshots/settings_en.png) |

![About](docs/screenshots/about_en.png)

## Install

**Requirements**: a Redrix device running Windows 11 (the basic CoolStar drivers for touchpad, audio etc. need to be in place).

Everything CrosKeys needs is packed into the exe: the Python runtime, PySide6 and the other libraries, CoolStar `ectool.exe` / `crosecservice.exe` and the crosec driver packages (2.0.7). A fresh Windows install does **not** need Python, a separate ectool or the VC++ runtime; if the crosec driver is missing it is installed automatically on first launch. An existing `C:\Program Files\crosec\` installation is preferred; otherwise the bundled copies are unpacked to `%LOCALAPPDATA%\CrosKeys\crosec\`.

1. Open [Releases](../../releases) and download `CrosKeys-v1.7.zip` (or `CrosKeys.exe` directly).
2. Extract it, open an **administrator PowerShell** in that folder and run:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install.ps1
   ```

   The script copies the app to `C:\Program Files\CrosKeys` (an older `%LOCALAPPDATA%\Programs\CrosKeys` copy is removed automatically), creates a Start Menu shortcut, registers a logon scheduled task and launches it.
3. Alternatively, just double-click `CrosKeys.exe` (one UAC prompt; admin rights are needed for the touchpad switch).
4. The app lives in the system tray: double-click the icon to open the panel. Closing the window only hides it; use the tray menu to quit.

## Default keys

| Top-row key | Default action | F1–F12 mode |
|---|---|---|
| Esc | Esc | — |
| Back | Browser back | F1 |
| Refresh | Browser refresh | F2 |
| Fullscreen | F11 | F3 |
| Overview | Task view (Win+Tab) | F4 |
| Screenshot | Screenshot (Win+Shift+S) | F5 |
| Brightness − | Screen brightness down | F6 |
| Brightness + | Screen brightness up | F7 |
| Backlight | Cycle 0/20/40/60/80/100% | F8 |
| Play / Pause | Play / pause | F9 |
| Mic mute | Toggle microphone mute | F10 |
| Mute | System mute | F11 |
| Volume − | Volume down | F12 |
| Volume + | Volume up | — |
| Lock | Lock the screen | — |

Other defaults: `Ctrl+Backspace` = Delete, `Ctrl+Alt+C` = CapsLock toggle, `Ctrl+Alt+T` = touchpad toggle, `Ctrl+Alt+F` = function-key mode. Everything can be re-recorded on the Key Mapping page.

> Tip: Windows sees Volume+ as the CapsLock scan code. While CrosKeys is running it is taken over as Volume+; after exit it behaves as CapsLock again.

## Files

| Item | Path |
|---|---|
| Program | `C:\Program Files\CrosKeys\CrosKeys.exe` |
| Config | `%APPDATA%\CrosKeys\config.json` |
| Log | `%APPDATA%\CrosKeys\app.log` |
| Bundled tool cache | `%LOCALAPPDATA%\CrosKeys\crosec\` (ectool / crosecservice, used only when crosec is not installed system-wide) |

## Run / build from source

Python 3.13 (64-bit) is required:

```powershell
pip install -r requirements.txt
python app.py
python -m PyInstaller --noconfirm CrosKeys.spec
```

## Device support

This project is **adapted to the Redrix only**; the hardware constants come from measurements on the real device:

- EC: CoolStar `ectool.exe` 2.0.7 (bundled; an existing `C:\Program Files\crosec` installation takes precedence); keyboard backlight uses PWM channel `kb`; 2 fans; the bundled crosec driver packages are installed automatically when the driver is missing
- Top-row key codes: reported as F1–F12 in order; Volume+ = CapsLock (`0x14/0x3A`), Lock = Win+L
- Touchpad: matched through SetupAPI by HID usage page `UP:000D_U:0005` (`HID\ELAN2703&COL02` on this unit)
- Factory backlight daemon: `crosecservice.exe` (stopped on start, restarted on exit; the bundled copy is used when crosec is not installed)
- Screen brightness: WMI `root\wmi` `WmiMonitorBrightnessMethods`

Porting to another Chromebook means editing the constants in `croskeys/ec.py`, `croskeys/keymap.py` and `croskeys/touchpad.py` and re-testing; other models are not supported by default.

## Tests

Scripts in `probe/` were used during development:

| Script | Purpose |
|---|---|
| `t_unit.py` | Pure logic checks (worker queue, config migration, key names, visible / hidden poll cadence, log rotation, bundled ectool resolution / unpacking, key capture, backlight takeover watchdog / drift restore, charge-mode reset recovery, saved backlight target, autostart install dir), no hardware access |
| `t_brightstep.py` | Brightness steps 1 / 2 / 5% on the real panel |
| `t_ui.py` | Theme / language switch, reset bindings |
| `shot.py [dir] [light\|dark] [zh\|en\|ru]` | Renders the 5 pages to PNG |
| `functest2.py` | Sends real key presses to the installed app (CapsLock / touchpad / backlight) |
| `t_touch.py` | Touchscreen checks: simulated finger swipe / slider drag / taps, control sizes, grouped menu, 60 fps scroller setting |
| `bench_scroll.py` | Scroll performance benchmark: full-window repaint time per page (~10 ms / frame at 2x DPI) |
| `bench_flick.py` | Inertia frame rate: scroll event rate after a flick (~60 Hz) |

## Known limitations

- A low-level keyboard hook cannot tell the built-in keyboard from an external one: F1–F12 on a USB keyboard also trigger top-row bindings (switch to F1–F12 mode for native F keys).
- The touchpad switch needs administrator rights; launching the exe manually shows a UAC prompt, the logon task does not.
- Re-enabling the touchpad briefly blanks the backlight for about a second; it is restored automatically (keyboard-stack behaviour, compensated by the app).
- Redrix only. Switching theme / language rebuilds the whole window, so a slider being dragged is released.
- Touch gestures cover page scrolling and controls only; moving / resizing the window stays with the Windows title bar.

Detailed notes, pitfalls and measurements (Chinese): [docs/manual.zh-CN.md](docs/manual.zh-CN.md).

## License

[MIT](LICENSE). Third-party: PySide6 (LGPLv3), pycaw, comtypes, pywin32. The bundled CoolStar crosec tools and drivers (`ectool.exe`, `crosecservice.exe`, crosec driver packages) come from [coolstar/driverinstallers](https://github.com/coolstar/driverinstallers) and are distributed under GPL-2.0 — see [vendor/crosec/README.md](vendor/crosec/README.md).
