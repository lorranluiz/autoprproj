from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppInfo:
    name: str
    version: str
    last_update: str
    description: str
    developer_name: str
    developer_email: str
    developer_pix: str


DEFAULT_APP_INFO = AppInfo(
    name="Autoprproj",
    version="0.1.0",
    last_update="06 de maio de 2026",
    description="Gerenciador visual de estrutura e projetos de video\npara fluxos de producao YouTube e Reels.",
    developer_name="Lorran Luiz O. Neves",
    developer_email="lorranluiz.neki2@gmail.com",
    developer_pix="lorranluiz.neki2@gmail.com",
)


def resolve_metadata_file() -> Path:
    if getattr(sys, "frozen", False):
        base_dir = Path(sys.executable).resolve().parent
    else:
        base_dir = Path(__file__).resolve().parent.parent
    return base_dir / "config" / "app_metadata.json"


def load_app_info() -> AppInfo:
    payload = asdict(DEFAULT_APP_INFO)
    metadata_file = resolve_metadata_file()

    if metadata_file.exists():
        try:
            data = json.loads(metadata_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in payload:
                    value = data.get(key)
                    if isinstance(value, str) and value.strip():
                        payload[key] = value.strip()
        except Exception:
            pass

    return AppInfo(**payload)
