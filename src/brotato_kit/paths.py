"""Cross-OS Steam, Brotato, Workshop, user:// (including Proton), and package asset path resolvers."""

from __future__ import annotations

import importlib.resources as importlib_resources
import os
import platform
import re
import sys
from pathlib import Path
from typing import Iterable, List, Optional

from . import BROTATO_APP_ID, MOD_ID


def get_assets_root() -> Path:
    """Return filesystem path to read-only bundled `_assets` via importlib.resources."""
    ref = importlib_resources.files("brotato_kit").joinpath("_assets")
    return Path(str(ref))


def parse_libraryfolders_vdf(vdf_path: Path) -> List[Path]:
    """Parse Steam libraryfolders.vdf and return unescaped Steam library root paths."""
    if not vdf_path.exists():
        return []
    text = vdf_path.read_text(encoding="utf-8", errors="ignore")
    libs: List[Path] = []
    # Match `"path"  "D:\\steam"` (VDF escapes backslashes as \\)
    for m in re.finditer(r'"path"\s+"([^"]+)"', text):
        raw = m.group(1).replace("\\\\", "\\")
        p = Path(raw)
        if p not in libs:
            libs.append(p)
    return libs


def _windows_registry_steam_path() -> Optional[Path]:
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            val, _ = winreg.QueryValueEx(key, "SteamPath")
            if val:
                return Path(str(val))
    except OSError:
        return None
    return None


def detect_steam_roots(
    explicit_steam_dir: Optional[Path] = None,
    *,
    env: Optional[dict[str, str]] = None,
    system_name: Optional[str] = None,
    home_dir: Optional[Path] = None,
) -> List[Path]:
    """
    Detect Steam installation roots in strict precedence order:
    1. Explicit CLI/config path
    2. BROTATO_KIT_STEAM_DIR env var
    3. Windows Registry HKCU\\Software\\Valve\\Steam\\SteamPath
    4. OS standard locations (Linux native + Flatpak, macOS, Windows defaults)
    """
    e = env if env is not None else os.environ
    sys_name = (system_name or platform.system()).lower()
    home = home_dir or Path.home()

    candidates: List[Path] = []
    if explicit_steam_dir:
        candidates.append(Path(explicit_steam_dir))
    if e.get("BROTATO_KIT_STEAM_DIR"):
        candidates.append(Path(e["BROTATO_KIT_STEAM_DIR"]))

    if sys_name.startswith("win"):
        reg_p = _windows_registry_steam_path()
        if reg_p:
            candidates.append(reg_p)
        for p in (
            Path(r"C:\Program Files (x86)\Steam"),
            Path(r"C:\Program Files\Steam"),
            Path(r"D:\steam"),
            Path(r"D:\Steam"),
            Path(r"D:\SteamLibrary"),
        ):
            candidates.append(p)
    elif sys_name == "darwin":
        candidates.append(home / "Library" / "Application Support" / "Steam")
    else:
        candidates.extend(
            [
                home / ".steam" / "steam",
                home / ".local" / "share" / "Steam",
                home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam",
            ]
        )

    existing: List[Path] = []
    seen = set()
    for c in candidates:
        try:
            key = str(c).lower() if sys_name.startswith("win") else str(c)
        except Exception:
            key = str(c)
        if key not in seen and c.exists():
            seen.add(key)
            existing.append(c)
    return existing


def detect_steam_libraries(steam_roots: Iterable[Path]) -> List[Path]:
    """Expand Steam roots using libraryfolders.vdf into all SteamLibrary roots."""
    libs: List[Path] = []
    seen = set()

    def _add(p: Path) -> None:
        key = str(p).lower()
        if key not in seen and p.exists():
            seen.add(key)
            libs.append(p)

    for root in steam_roots:
        _add(root)
        for vdf in (
            root / "steamapps" / "libraryfolders.vdf",
            root / "config" / "libraryfolders.vdf",
        ):
            for lib in parse_libraryfolders_vdf(vdf):
                _add(lib)
    return libs


def detect_brotato_dir(
    explicit_game_dir: Optional[Path] = None,
    steam_roots: Optional[List[Path]] = None,
) -> Optional[Path]:
    """Locate Brotato installation directory containing Brotato.exe / Brotato.pck."""
    if explicit_game_dir and Path(explicit_game_dir).exists():
        return Path(explicit_game_dir)
    roots = steam_roots if steam_roots is not None else detect_steam_roots()
    for lib in detect_steam_libraries(roots):
        cand = lib / "steamapps" / "common" / "Brotato"
        if cand.exists():
            return cand
    return None


def detect_workshop_dir(
    brotato_dir: Optional[Path] = None,
    steam_roots: Optional[List[Path]] = None,
) -> Optional[Path]:
    """Locate Steam Workshop directory for Brotato (app 1942280)."""
    if brotato_dir:
        # <lib>/steamapps/common/Brotato -> <lib>/steamapps/workshop/content/1942280
        cand = brotato_dir.parent.parent / "workshop" / "content" / BROTATO_APP_ID
        # Never select a workshop from an unrelated Steam library when the game is known.
        return cand if cand.is_dir() else None
    roots = steam_roots if steam_roots is not None else detect_steam_roots()
    for lib in detect_steam_libraries(roots):
        cand = lib / "steamapps" / "workshop" / "content" / BROTATO_APP_ID
        if cand.exists():
            return cand
    return None


def resolve_brotato_user_dir(
    *,
    explicit_user_dir: Optional[Path] = None,
    steam_roots: Optional[List[Path]] = None,
    env: Optional[dict[str, str]] = None,
    system_name: Optional[str] = None,
    home_dir: Optional[Path] = None,
) -> Path:
    """
    Resolve Brotato Godot `user://` directory across Windows, native Linux, macOS,
    and Linux/Steam Deck Proton (`compatdata/1942280/pfx/.../AppData/Roaming/Brotato`).
    """
    e = env if env is not None else os.environ
    sys_name = (system_name or platform.system()).lower()
    home = home_dir or Path.home()

    if explicit_user_dir:
        return Path(explicit_user_dir)
    if e.get("BROTATO_KIT_USER_DIR"):
        return Path(e["BROTATO_KIT_USER_DIR"])

    if sys_name.startswith("win"):
        appdata = Path(e.get("APPDATA") or (home / "AppData" / "Roaming"))
        return appdata / "Brotato"

    if sys_name == "darwin":
        for cand in (
            home / "Library" / "Application Support" / "Brotato",
            home / "Library" / "Application Support" / "Godot" / "app_userdata" / "Brotato",
        ):
            if cand.exists():
                return cand
        return home / "Library" / "Application Support" / "Brotato"

    # Linux / SteamOS: check Proton prefix first, then native custom_user_dir & Godot default
    roots = steam_roots if steam_roots is not None else detect_steam_roots(env=e, system_name=sys_name, home_dir=home)
    for lib in detect_steam_libraries(roots):
        proton_user = (
            lib
            / "steamapps"
            / "compatdata"
            / BROTATO_APP_ID
            / "pfx"
            / "drive_c"
            / "users"
            / "steamuser"
            / "AppData"
            / "Roaming"
            / "Brotato"
        )
        if proton_user.exists():
            return proton_user

    xdg_data = Path(e.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    for cand in (xdg_data / "Brotato", xdg_data / "godot" / "app_userdata" / "Brotato"):
        if cand.exists():
            return cand
    return xdg_data / "Brotato"


def find_duplicate_agent_bridge_mods(
    brotato_dir: Optional[Path],
    workshop_dir: Optional[Path],
) -> List[Path]:
    """Scan both `<Brotato>/mods/` and `<Workshop>/1942280/` for LocalAI-AgentBridge zip files."""
    found: List[Path] = []
    if brotato_dir:
        mods_dir = brotato_dir / "mods"
        if mods_dir.exists():
            for p in mods_dir.glob("*.zip"):
                if MOD_ID.lower() in p.name.lower():
                    found.append(p)
    if workshop_dir and workshop_dir.exists():
        for p in workshop_dir.rglob("*.zip"):
            if MOD_ID.lower() in p.name.lower():
                found.append(p)
    return found
