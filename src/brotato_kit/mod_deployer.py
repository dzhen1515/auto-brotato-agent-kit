"""Cross-OS LocalAI-AgentBridge mod packaging, validation, deployment, undeploy, and mod config writer."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional

from . import BROTATO_APP_ID, MOD_ID, __version__
from .errors import CONFIG_INVALID, DEPLOY_GAME_RUNNING, KitError
from .paths import (
    detect_brotato_dir,
    detect_steam_roots,
    detect_workshop_dir,
    find_duplicate_agent_bridge_mods,
    get_assets_root,
    resolve_brotato_user_dir,
)


def is_brotato_running() -> bool:
    """Detect whether Brotato game process is currently active (best-effort cross-OS)."""
    try:
        if sys.platform == "win32":
            try:
                out = subprocess.check_output(
                    ["tasklist", "/FI", "IMAGENAME eq Brotato.exe", "/NH"],
                    stderr=subprocess.DEVNULL, timeout=3,
                )
                return b"brotato.exe" in out.lower()
            except (OSError, subprocess.SubprocessError):
                # Restricted Windows sessions may deny tasklist even when the game is visible.
                if not shutil.which("pwsh"):
                    return False
                out = subprocess.check_output(
                    ["pwsh", "-NoProfile", "-NonInteractive", "-Command",
                     "(Get-Process -Name Brotato -ErrorAction SilentlyContinue).Id"],
                    stderr=subprocess.DEVNULL, timeout=5,
                )
                return bool(out.strip())
        out = subprocess.check_output(
            ["pgrep", "-f", "Brotato"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        return bool(out.strip())
    except Exception:
        return False


def _bridge_target(game_dir: Path, workshop_item: Optional[str]) -> Path:
    """Only use an explicitly selected existing Workshop directory in this game's library."""
    if workshop_item is None:
        return game_dir / "mods" / f"{MOD_ID}.zip"
    if not isinstance(workshop_item, str) or not re.fullmatch(r"[1-9][0-9]{0,19}", workshop_item):
        raise KitError(CONFIG_INVALID, "Expected a numeric Steam Workshop item ID")
    library = game_dir.resolve().parent.parent
    root = library / "workshop" / "content" / BROTATO_APP_ID
    item = root / workshop_item
    if not item.is_dir() or item.resolve() != item:
        raise KitError(CONFIG_INVALID, f"Workshop item folder not found or redirected: {item}",
                       "Select an existing item in the same Steam library as Brotato.")
    return item / f"{MOD_ID}.zip"


def build_and_validate_mod_zip(output_zip: Path, *, mod_source_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Package LocalAI-AgentBridge into a ModLoader-compatible zip and validate its internal structure."""
    src_dir = mod_source_dir or (get_assets_root() / "mod" / MOD_ID)
    manifest_path = src_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest.json at {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    compat_versions = manifest.get("extra", {}).get("godot", {}).get("compatible_game_version", [])
    if not compat_versions:
        raise ValueError("manifest.json missing extra.godot.compatible_game_version")

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = output_zip.with_suffix(".zip.tmp")
    backup = output_zip.with_suffix(".zip.bak")
    if any(path.is_symlink() for path in (output_zip, tmp_zip, backup)):
        raise KitError(CONFIG_INVALID, "Refusing to write through a redirected bridge archive")
    entries = []
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(src_dir).as_posix()
                arcname = f"mods-unpacked/{MOD_ID}/{rel}"
                zf.write(file_path, arcname)
                entries.append(arcname)

    # Self-verify zip structure (forward slashes + manifest present)
    with zipfile.ZipFile(tmp_zip, "r") as zf:
        names = zf.namelist()
        expected_manifest = f"mods-unpacked/{MOD_ID}/manifest.json"
        if expected_manifest not in names:
            tmp_zip.unlink(missing_ok=True)
            raise ValueError(f"Zip validation failed: missing {expected_manifest}")
        if any("\\" in n for n in names):
            tmp_zip.unlink(missing_ok=True)
            raise ValueError("Zip validation failed: backslash path found in zip entry")

    if output_zip.exists():
        shutil.copy2(output_zip, backup)
    tmp_zip.replace(output_zip)

    return {
        "zip_path": str(output_zip),
        "mod_version": manifest.get("version_number", __version__),
        "compatible_game_version": compat_versions,
        "file_count": len(entries),
        "entries": entries,
    }


def write_mod_runtime_config(
    user_dir: Path,
    *,
    mute_game: Optional[bool] = None,
    disable_pause_on_focus_lost: bool = True,
    port: int = 18888,
) -> Path:
    """Write user://mod_configs/LocalAI-AgentBridge.json read by the mod on startup."""
    cfg_dir = user_dir / "mod_configs"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / f"{MOD_ID}.json"

    existing: Dict[str, Any] = {}
    if cfg_path.exists():
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    existing["port"] = int(port)
    existing["disable_pause_on_focus_lost"] = bool(disable_pause_on_focus_lost)
    if mute_game is not None:
        existing["mute_audio"] = bool(mute_game)

    tmp = cfg_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(cfg_path)
    return cfg_path


def deploy_mod(
    *,
    game_dir: Optional[Path] = None,
    steam_dir: Optional[Path] = None,
    user_dir: Optional[Path] = None,
    mute_game: Optional[bool] = None,
    port: int = 18888,
    workshop_item: Optional[str] = None,
    check_running: bool = True,
) -> Dict[str, Any]:
    """Deploy to mods/ or an explicitly selected Steam Workshop item directory."""
    if check_running and is_brotato_running():
        raise KitError(
            DEPLOY_GAME_RUNNING,
            "Brotato is currently running; close the game before deploying the mod.",
            "Close Brotato and re-run `brotato-kit deploy-mod`.",
        )

    roots = detect_steam_roots(steam_dir)
    bdir = detect_brotato_dir(game_dir, roots)
    if bdir is None:
        raise KitError(
            "CONFIG_INVALID",
            "Could not locate Brotato installation directory.",
            "Pass `--game-dir <path>` or set `BROTATO_KIT_GAME_DIR`.",
        )

    if not 1024 <= port <= 65535:
        raise KitError(CONFIG_INVALID, "AgentBridge port must be in 1024..65535")
    target_zip = _bridge_target(bdir, workshop_item)
    wdir = detect_workshop_dir(bdir, roots)
    others = [p for p in find_duplicate_agent_bridge_mods(bdir, wdir) if p.resolve() != target_zip.resolve()]
    if others:
        raise KitError(CONFIG_INVALID, "Another AgentBridge archive is already installed",
                       "Select the existing --workshop-item ID or back up the other bridge outside the loader directories.",
                       {"archives": [str(p) for p in others]})
    info = build_and_validate_mod_zip(target_zip)

    udir = resolve_brotato_user_dir(explicit_user_dir=user_dir, steam_roots=roots)
    if udir.exists():
        mod_cfg = write_mod_runtime_config(udir, mute_game=mute_game, port=port)
        info["mod_config_path"] = str(mod_cfg)
    else:
        info["mod_config_path"] = None
    info["brotato_dir"] = str(bdir)
    info["workshop_dir"] = str(wdir) if wdir else None
    if workshop_item is None:
        info["hint"] = "Steam may ignore mods/. Confirm the running bridge with setup --check after launch."
    return info


def undeploy_mod(
    *,
    game_dir: Optional[Path] = None,
    steam_dir: Optional[Path] = None,
    restore_backup: bool = False,
    workshop_item: Optional[str] = None,
    check_running: bool = True,
) -> Dict[str, Any]:
    """Remove deployed LocalAI-AgentBridge.zip (and optionally restore .bak)."""
    if check_running and is_brotato_running():
        raise KitError(
            DEPLOY_GAME_RUNNING,
            "Brotato is currently running; close the game before undeploying.",
            "Close Brotato and re-run `brotato-kit undeploy-mod`.",
        )
    roots = detect_steam_roots(steam_dir)
    bdir = detect_brotato_dir(game_dir, roots)
    if bdir is None:
        return {"removed": False, "reason": "brotato_dir_not_found"}

    target_zip = _bridge_target(bdir, workshop_item)
    bak_zip = target_zip.with_suffix(".zip.bak")
    removed = False
    if target_zip.exists():
        target_zip.unlink()
        removed = True
    restored = False
    if restore_backup and bak_zip.exists():
        bak_zip.replace(target_zip)
        restored = True
    return {"removed": removed, "restored_backup": restored, "target_zip": str(target_zip)}
