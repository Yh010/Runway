"""Project paths and defaults shared by the command-line entry points."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "takehome-B-data" / "takehome-B-data"
WEB = ROOT / "web" / "dist"
DEFAULT_MODEL = "qwen3:4b"
DEFAULT_DETAIL_MODEL = "qwen2.5-coder:3b"
MODELS = (DEFAULT_MODEL, DEFAULT_DETAIL_MODEL)


def load_settings(path=ROOT / ".env"):
    """Allow process-level overrides of the supported local settings."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() in {"RUNWAY_MODEL", "RUNWAY_DETAIL_MODEL", "OLLAMA_HOST", "RUNWAY_PORT"}:
            os.environ.setdefault(key.strip(), value.strip())
