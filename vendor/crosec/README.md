# Bundled CoolStar crosec tools

CrosKeys ships the userland tools and driver packages from CoolStar's **crosec 2.0.7**
package so that a fresh Windows install needs nothing else for EC access (no separate
ectool install, no Python).

| File | Source | Notes |
| --- | --- | --- |
| `ectool.exe` | `coolstar/driverinstallers` → `crosec/utils/ectool.exe` | 190,976 bytes, SHA-256 `92e89ce36be3ba65bade8b7c873f27570899e51ea4b1df53b47475d29a510367` |
| `crosecservice.exe` | `coolstar/driverinstallers` → `crosec/utils/crosecservice.exe` | 17,920 bytes, SHA-256 `aa70fc0e3bcfd03ad53d0e5442dbd5a9fad46e1e2e5975c13f84186e35fde709` |
| `drivers/*` | `coolstar/driverinstallers` → `crosec/drivers/crosec/` | crosecbus, croseccodec, croseci2c, crosectypec, crosecvivaldi, croskblight, crossensors (`.inf/.sys/.cat`) |

These are byte-identical to the files in CoolStar's `crosec.2.0.7-installer.exe`
(https://github.com/coolstar/driverinstallers, folder `crosec/`). The binaries are
part of the Chrome EC project (https://chromium.googlesource.com/chromiumos/platform/ec)
and are distributed under GPL-2.0; the driver packages are CoolStar's signed builds.
They are bundled unmodified as third-party components; CrosKeys' own code stays MIT.

At runtime CrosKeys prefers an existing `C:\Program Files\crosec\` installation and
falls back to these copies (extracted once to `%LOCALAPPDATA%\CrosKeys\crosec\`).
The driver packages are only installed (via `pnputil /add-driver … /install`) when
`crosecbus.sys` is missing and the `ACPI\GOOG0004` device is present.
