"""Unified layered configuration for brotato-agent-kit.

Precedence (highest -> lowest):
  1. CLI arguments
  2. Environment variables (BROTATO_KIT_*)
  3. ./brotato-kit.toml (project/cwd)
  4. User config directory (OS-specific brotato-kit/config.toml)
  5. Built-in defaults
"""

from __future__ import annotations

import os
import platform
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .errors import CONFIG_INVALID, KitError


def _platform_default_dirs(
    system_name: Optional[str] = None,
    env: Optional[dict[str, str]] = None,
    home_dir: Optional[Path] = None,
) -> Tuple[Path, Path, Path]:
    """Return (config_dir, state_dir, cache_dir) OS platform defaults."""
    e = env if env is not None else os.environ
    sys_name = (system_name or platform.system()).lower()
    home = home_dir or Path.home()

    if sys_name.startswith("win"):
        local_app = Path(e.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        base = local_app / "brotato-kit"
        return base, base / "state", base / "cache"
    if sys_name == "darwin":
        base = home / "Library" / "Application Support" / "brotato-kit"
        return base, base / "state", home / "Library" / "Caches" / "brotato-kit"

    cfg_base = Path(e.get("XDG_CONFIG_HOME") or (home / ".config")) / "brotato-kit"
    state_base = Path(e.get("XDG_STATE_HOME") or (home / ".local" / "state")) / "brotato-kit"
    cache_base = Path(e.get("XDG_CACHE_HOME") or (home / ".cache")) / "brotato-kit"
    return cfg_base, state_base, cache_base


def find_project_root(start_dir: Optional[Path] = None) -> Optional[Path]:
    """Walk upward from start_dir looking for brotato-kit.toml or brotato-agent-kit pyproject.toml."""
    cur = (start_dir or Path.cwd()).resolve()
    for d in [cur, *cur.parents]:
        if (d / "brotato-kit.toml").exists():
            return d
        pp = d / "pyproject.toml"
        if pp.exists():
            try:
                data = tomllib.loads(pp.read_text(encoding="utf-8"))
                if data.get("project", {}).get("name") == "brotato-agent-kit":
                    return d
            except Exception:
                pass
    return None


def _load_toml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise KitError(CONFIG_INVALID, f"Invalid TOML in {path}: {exc}", "Fix syntax errors in the config file.") from exc


@dataclass
class KitConfig:
    host: str = "127.0.0.1"
    port: int = 18888
    state_dir: Path = field(default_factory=lambda: Path("state"))
    cache_dir: Path = field(default_factory=lambda: Path("cache"))
    steam_dir: Optional[Path] = None
    game_dir: Optional[Path] = None
    user_dir: Optional[Path] = None
    project_root: Optional[Path] = None
    sources: Dict[str, str] = field(default_factory=dict)

    def to_resolved_dict(self) -> Dict[str, Any]:
        return {
            "host": {"value": self.host, "source": self.sources.get("host", "default")},
            "port": {"value": self.port, "source": self.sources.get("port", "default")},
            "state_dir": {"value": str(self.state_dir), "source": self.sources.get("state_dir", "default")},
            "cache_dir": {"value": str(self.cache_dir), "source": self.sources.get("cache_dir", "default")},
            "steam_dir": {"value": str(self.steam_dir) if self.steam_dir else None, "source": self.sources.get("steam_dir", "default")},
            "game_dir": {"value": str(self.game_dir) if self.game_dir else None, "source": self.sources.get("game_dir", "default")},
            "user_dir": {"value": str(self.user_dir) if self.user_dir else None, "source": self.sources.get("user_dir", "default")},
            "project_root": str(self.project_root) if self.project_root else None,
        }


def load_config(
    *,
    cli_overrides: Optional[Dict[str, Any]] = None,
    cwd: Optional[Path] = None,
    env: Optional[dict[str, str]] = None,
    system_name: Optional[str] = None,
    home_dir: Optional[Path] = None,
) -> KitConfig:
    cli = {k: v for k, v in (cli_overrides or {}).items() if v is not None}
    e = env if env is not None else os.environ
    work_dir = (cwd or Path.cwd()).resolve()
    proj_root = find_project_root(work_dir)
    user_cfg_dir, plat_state, plat_cache = _platform_default_dirs(system_name, e, home_dir)

    user_toml_path = user_cfg_dir / "config.toml"
    cwd_toml_path = (proj_root / "brotato-kit.toml") if proj_root else (work_dir / "brotato-kit.toml")
    user_toml = _load_toml(user_toml_path)
    cwd_toml = _load_toml(cwd_toml_path) if cwd_toml_path.exists() else {}

    sources: Dict[str, str] = {}

    def _pick(
        key: str,
        env_key: str,
        toml_section: str,
        toml_key: str,
        default_val: Any,
        default_label: str = "default",
    ) -> Any:
        if key in cli:
            sources[key] = "cli"
            return cli[key]
        if e.get(env_key):
            sources[key] = f"env:{env_key}"
            return e[env_key]
        if toml_key in cwd_toml.get(toml_section, {}):
            sources[key] = f"toml:{cwd_toml_path}"
            return cwd_toml[toml_section][toml_key]
        if toml_key in user_toml.get(toml_section, {}):
            sources[key] = f"toml:{user_toml_path}"
            return user_toml[toml_section][toml_key]
        sources[key] = default_label
        return default_val

    host = str(_pick("host", "BROTATO_KIT_HOST", "game", "host", "127.0.0.1"))
    port_raw = _pick("port", "BROTATO_KIT_PORT", "game", "port", 18888)
    try:
        port = int(port_raw)
        if not (1024 <= port <= 65535):
            raise ValueError("port out of range")
    except Exception as exc:
        raise KitError(CONFIG_INVALID, f"Invalid port: {port_raw}", "Set an AgentBridge port (1024-65535).") from exc

    default_state = (proj_root / "state") if proj_root else plat_state
    default_state_src = "project_root" if proj_root else "platform_default"
    state_dir = Path(str(_pick("state_dir", "BROTATO_KIT_STATE_DIR", "paths", "state_dir", default_state, default_state_src))).expanduser().resolve()

    default_cache = state_dir.parent / "cache" if state_dir.name == "state" else plat_cache
    cache_dir = Path(str(_pick("cache_dir", "BROTATO_KIT_CACHE_DIR", "paths", "cache_dir", default_cache, "derived_from_state_dir"))).expanduser().resolve()

    steam_raw = _pick("steam_dir", "BROTATO_KIT_STEAM_DIR", "paths", "steam_dir", None)
    game_raw = _pick("game_dir", "BROTATO_KIT_GAME_DIR", "paths", "game_dir", None)
    user_raw = _pick("user_dir", "BROTATO_KIT_USER_DIR", "paths", "user_dir", None)

    return KitConfig(
        host=host,
        port=port,
        state_dir=state_dir,
        cache_dir=cache_dir,
        steam_dir=Path(str(steam_raw)).expanduser() if steam_raw else None,
        game_dir=Path(str(game_raw)).expanduser() if game_raw else None,
        user_dir=Path(str(user_raw)).expanduser() if user_raw else None,
        project_root=proj_root,
        sources=sources,
    )
