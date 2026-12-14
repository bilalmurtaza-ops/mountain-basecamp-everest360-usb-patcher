# Mountain Base Camp — `Everest360_USB.dll` Stability Patcher (Windows)

An independent, open-source Python patcher that fixes the **`0xC0000005` Access Violation crash** in `BaseCamp.Service.exe` caused by `Everest360_USB.dll` on Windows.

> **Important:** This repository does **not** host or distribute any `.dll`, `.exe`, or proprietary files from Mountain Base Camp. It only provides an original Python script that patches *your own* locally installed copy of `Everest360_USB.dll` in-place.

---

## Why This Exists (The Bug)

**TL;DR (for non-techies):** Mountain's software expects extra add-on hardware (like a media dial or dock) that smaller keyboards like the Everest 60 don't have. When it can't find those add-ons, it accidentally saves a placeholder number instead of "nothing." Later, when you change your keyboard's lighting, the background service tries to use that placeholder as a real device, crashes immediately, and leaves the Base Camp app frozen. This patch adds a simple safety check so the service ignores those invalid placeholders instead of crashing.

On keyboards without attached sub-devices (for example, **Mountain Everest 60**, which has no dock or media dial), `Everest360_USB.dll` can leave small integer device indices (`1`, `10`, `130`) in global handle pointers instead of `NULL` (`0`).

When `BaseCamp.Service.exe` later sends lighting or feature commands through `hid_send_feature_report`, `hid_get_feature_report`, `hid_read`, or `hid_close`, it passes that small integer (e.g., `1`) as a `hid_device*` pointer. Dereferencing `[1 + 0x14]` (`0x00000015` in Windows' reserved zero-page) triggers an immediate `0xC0000005` Access Violation, killing `BaseCamp.Service.exe` and leaving the Base Camp UI unresponsive.

### What `patch_everest360_usb.py` Does
- **64 KB Pointer Range Guards:** Hooks `hid_send_feature_report`, `hid_get_feature_report`, `hid_read`, and `hid_close` to check `cmp dword ptr [esp+4], 0x10000`. Any invalid/small-integer handle safely returns `-1` (or `0` for `hid_close`) instead of crashing.
- **Null-Handle & Reconnect Guards:** Adds safety checks and retry logic in the USB worker path.
- **Zero Bloatware Changes:** Only patches `Everest360_USB.dll` for stability — it does **not** remove any UI features, services, or other components.
- **Strict Hash Verification & Automatic Backup:** Verifies the exact original SHA-256 before modifying anything, saves `Everest360_USB.dll.bak`, and verifies the patched SHA-256 afterward.

---

## Requirements & Caveats (Read Before Using)

1. **Exact DLL Version Match Only:**
   - Supported original file: `Everest360_USB.dll` (`93,760` bytes)
   - Original `SHA-256`: `34468b8502b15f682fbdb1f0875c2d34a91d977cab87eaeb332f226d97ac72c3`
   - Patched `SHA-256`: `3b447d778feddc9fb68cb0430409798367ccc348b9e80413438b4b0aacee5147`
   - If your installed `Everest360_USB.dll` has a different hash/version, the script will **refuse to modify it** so it cannot corrupt your installation.
2. **Scope of Fix:**
   - This patch **fixes the `0xC0000005` service crash** in `BaseCamp.Service.exe` caused by `Everest360_USB.dll`.
   - It does **not** modify `BaseCamp.Service.exe`, `BaseCamp.Service.exe.config`, or Electron's `resources/app.asar` (so separate Electron UI minimize/IPC issues, if any exist on your system, are outside the scope of this DLL patch).
3. **Administrator Privileges Required:**
   - `BaseCampService` runs as a Windows service and locks `Everest360_USB.dll` while running. You must stop the service from an **Administrator** Command Prompt / PowerShell before patching.
4. **Python 3 Required:**
   - Uses only the Python 3 standard library (`pip` packages are **not** required).

---

## Usage

### 1. Stop Mountain Base Camp & `BaseCampService`
Close the Mountain Base Camp app completely (including from the system tray), then open **Command Prompt** or **PowerShell as Administrator** and run:

```cmd
net stop BaseCampService
```

### 2. Run the Patcher
Run the script pointing to your Mountain Base Camp installation folder (or directly to `Everest360_USB.dll`):

```cmd
python patch_everest360_usb.py --path "C:\Program Files (x86)\Mountain Base Camp\Everest360_USB.dll"
```

*(If `--path` is omitted, the script automatically checks the current directory and common install locations.)*

### 3. Restart the Service
```cmd
net start BaseCampService
```

*(Optional)* You can also configure Windows Service Manager to auto-restart `BaseCampService` if it ever stops for any other reason:
```cmd
sc failure BaseCampService reset= 60 actions= restart/1000/restart/2000/restart/5000
```

### Reverting / Restoring the Original DLL
If you ever want to restore the original unpatched DLL from `Everest360_USB.dll.bak`:

```cmd
net stop BaseCampService
python patch_everest360_usb.py --restore --path "C:\Program Files (x86)\Mountain Base Camp\Everest360_USB.dll"
net start BaseCampService
```

---

## Legal & Disclaimer

- **No Proprietary Files Distributed:** This repository contains **zero** copyrighted binaries, DLLs, executables, or proprietary source code from MOUNTAIN, 360 Service Agency GmbH, or Listan GmbH. Only the original patcher script (`patch_everest360_usb.py`) is provided here.
- **Independent Community Fix:** "MOUNTAIN", "Everest", and "Base Camp" are trademarks of their respective owners. This project is an unofficial, independent community bug-fix tool and is not affiliated with, endorsed by, or supported by MOUNTAIN.
- **No Warranty / Use at Your Own Risk:** This software is provided **"AS IS"**, without warranty of any kind, express or implied (see [LICENSE](LICENSE)). You are solely responsible for backing up your files and verifying compatibility with your system. The author(s) shall not be held liable for any damages, data loss, hardware/software issues, or warranty implications arising from the use of this script.
