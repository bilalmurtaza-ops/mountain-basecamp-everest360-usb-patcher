#!/usr/bin/env python3
"""
Everest360_USB.dll Stability Patcher for Mountain Base Camp (Windows)
---------------------------------------------------------------------
Applies binary stability patches to Mountain's Everest360_USB.dll in-place
on the user's own installed copy—no copyrighted binaries are distributed.

What this patch fixes:
  1. Adds 64 KB user-mode pointer range guards (cmp [esp+4], 0x10000) to
     hid_send_feature_report, hid_get_feature_report, hid_read, and hid_close,
     preventing 0xC0000005 Access Violation crashes when sub-device lookups
     leave integer indices (1, 10, 130) in handle pointers.
  2. Adds null-handle and device reconnect/disconnect safety guards in the
     USB worker paths so BaseCamp.Service.exe stays alive instead of crashing
     and leaving BaseCamp.UI.exe frozen.

Usage:
  python patch_everest360_usb.py
  python patch_everest360_usb.py --path "C:\\Program Files (x86)\\Mountain Base Camp\\Everest360_USB.dll"
  python patch_everest360_usb.py --restore
"""

import argparse
import hashlib
import os
import shutil
import sys

ORIG_SIZE = 93760
ORIG_SHA256 = "34468b8502b15f682fbdb1f0875c2d34a91d977cab87eaeb332f226d97ac72c3"
PATCHED_SHA256 = "3b447d778feddc9fb68cb0430409798367ccc348b9e80413438b4b0aacee5147"

DEFAULT_SEARCH_PATHS = [
    os.path.join(os.getcwd(), "Everest360_USB.dll"),
    r"C:\Program Files\Mountain Base Camp\Everest360_USB.dll",
    r"C:\Program Files (x86)\Mountain Base Camp\Everest360_USB.dll",
    r"G:\mountain everest\Mountain Base Camp\Everest360_USB.dll",
]

# (file_offset, expected_original_hex, patched_hex)
PATCHES = [
    # Make .text section writable/executable flag adjustment in PE header
    (0x00021F, "60", "e0"),

    # Disconnect / cleanup path jump + NOP pad
    (
        0x004AE2,
        "8b474489458c85c07457ff30ff15640001108b458c8b354c000110ff703cffd6"
        "8b458cff7050ffd68b458cff30ffd68b758cff761cff1584000110ff760c8b35"
        "e0010110ffd68b458cff7018ffd68b458cff7028ffd6ff758cffd68b758483c4"
        "10c7474400000000e9a70d0000",
        "e90f0e0000" + ("90" * 104),
    ),

    # Auto-reconnect / null-handle guard hooks
    (0x005F5E, "8b46448855b785c00f8405010000", "e9258d0000" + ("90" * 9)),
    (0x005F8D, "85c074738b7e", "e95e8d000090"),

    # Entrypoint hooks -> 64 KB pointer range guard trampolines
    (0x00CDF0, "558bec83ec0c", "e97b1f000090"),  # hid_close
    (0x00D210, "558bec8b4d08", "e93b1b000090"),  # hid_read
    (0x00D250, "558bec83ec08", "e9bb1a000090"),  # hid_send_feature_report
    (0x00D350, "558bec83ec20", "e9db19000090"),  # hid_get_feature_report

    # Code cave: reconnect & null-handle guard logic
    (0x00EC88, "00" * 11, "8855b78b464485c0754ce8"),
    (0x00EC97, "00" * 22, "58ff80e1ffffff83b8e1ffffff05723cc780e1ffffff"),
    (
        0x00ECB1,
        "00" * 34,
        "515289f1e8a66effff5a598b464485c07420c6466001c64665018b460885c0740c6a",
    ),
    (0x00ECD4, "00" * 5, "6a01680154"),
    (
        0x00ECDB,
        "00" * 36,
        "50ffd3e98972ffffe96574ffff909090909090909085c07505e90b73ffff5fe94e74ffff",
    ),

    # Code cave trampolines: cmp dword ptr [esp+4], 0x10000 -> safe error return
    (0x00ED10, "00" * 4, "817c2404"),
    (0x00ED16, "00", "01"),
    (0x00ED18, "00" * 17, "730483c8ffc3558bec83ec08e92de5ffff"),

    (0x00ED30, "00" * 4, "817c2404"),
    (0x00ED36, "00", "01"),
    (0x00ED38, "00" * 17, "730483c8ffc3558bec83ec20e90de6ffff"),

    (0x00ED50, "00" * 4, "817c2404"),
    (0x00ED56, "00", "01"),
    (0x00ED58, "00" * 17, "730483c8ffc3558bec8b4d08e9ade4ffff"),

    (0x00ED70, "00" * 4, "817c2404"),
    (0x00ED76, "00", "01"),
    (0x00ED78, "00" * 17, "730431c0c390558bec83ec0ce96de0ffff"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_dll_path(user_path: str | None) -> str:
    if user_path:
        if os.path.isdir(user_path):
            candidate = os.path.join(user_path, "Everest360_USB.dll")
        else:
            candidate = user_path
        if not os.path.isfile(candidate):
            raise FileNotFoundError(f"DLL not found at: {candidate}")
        return os.path.abspath(candidate)

    for candidate in DEFAULT_SEARCH_PATHS:
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)

    raise FileNotFoundError(
        "Could not auto-locate Everest360_USB.dll.\n"
        "Pass its path explicitly, e.g.:\n"
        '  python patch_everest360_usb.py --path "C:\\Program Files (x86)\\Mountain Base Camp\\Everest360_USB.dll"'
    )


def restore_backup(dll_path: str) -> int:
    backup_path = dll_path + ".bak"
    if not os.path.isfile(backup_path):
        print(f"[ERROR] Backup file not found: {backup_path}", file=sys.stderr)
        return 1

    shutil.copy2(backup_path, dll_path)
    with open(dll_path, "rb") as f:
        restored_hash = sha256_bytes(f.read())

    print(f"[OK] Restored {dll_path} from {backup_path}")
    print(f"     SHA-256: {restored_hash}")
    return 0


def apply_patch(dll_path: str, no_backup: bool = False) -> int:
    with open(dll_path, "rb") as f:
        data = bytearray(f.read())

    current_hash = sha256_bytes(data)
    print(f"Target : {dll_path}")
    print(f"Size   : {len(data)} bytes")
    print(f"SHA-256: {current_hash}")

    if current_hash == PATCHED_SHA256:
        print("[OK] Everest360_USB.dll is already patched and verified.")
        return 0

    if len(data) != ORIG_SIZE or current_hash != ORIG_SHA256:
        print(
            "[ERROR] File hash does not match the supported original Everest360_USB.dll.\n"
            f"        Expected SHA-256: {ORIG_SHA256}\n"
            f"        Actual SHA-256  : {current_hash}\n"
            "        Aborting without modifying the file.",
            file=sys.stderr,
        )
        return 1

    # Verify every original byte slice before mutating anything
    for offset, orig_hex, pat_hex in PATCHES:
        orig_bytes = bytes.fromhex(orig_hex)
        pat_bytes = bytes.fromhex(pat_hex)
        if len(orig_bytes) != len(pat_bytes):
            raise ValueError(f"Patch length mismatch at 0x{offset:06X}")
        actual_slice = bytes(data[offset : offset + len(orig_bytes)])
        if actual_slice != orig_bytes:
            raise ValueError(f"Unexpected bytes at 0x{offset:06X}")

    # Create backup
    backup_path = dll_path + ".bak"
    if not no_backup and not os.path.exists(backup_path):
        shutil.copy2(dll_path, backup_path)
        print(f"[OK] Backup saved to {backup_path}")

    # Apply patches
    for offset, _, pat_hex in PATCHES:
        pat_bytes = bytes.fromhex(pat_hex)
        data[offset : offset + len(pat_bytes)] = pat_bytes

    new_hash = sha256_bytes(data)
    if new_hash != PATCHED_SHA256:
        raise RuntimeError(
            f"Post-patch SHA-256 mismatch! Expected {PATCHED_SHA256}, got {new_hash}"
        )

    try:
        with open(dll_path, "wb") as f:
            f.write(data)
    except PermissionError:
        print(
            "[ERROR] Permission denied writing to Everest360_USB.dll.\n"
            "        1. Stop the service first: net stop BaseCampService\n"
            "        2. Close Mountain Base Camp completely.\n"
            "        3. Re-run this script from an Administrator terminal.",
            file=sys.stderr,
        )
        return 1

    print(f"[SUCCESS] Patched Everest360_USB.dll successfully!")
    print(f"          New SHA-256: {new_hash}")
    print("\nNext step (if service was stopped): net start BaseCampService")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Apply stability patches to Mountain Base Camp's Everest360_USB.dll."
    )
    parser.add_argument(
        "-p",
        "--path",
        help="Path to Everest360_USB.dll or the Mountain Base Camp installation directory.",
    )
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Restore Everest360_USB.dll from Everest360_USB.dll.bak.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not create a .bak backup before patching.",
    )
    args = parser.parse_args()

    try:
        dll_path = resolve_dll_path(args.path)
        if args.restore:
            return restore_backup(dll_path)
        return apply_patch(dll_path, no_backup=args.no_backup)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
