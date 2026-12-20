"""CSV and date adapters for the supplied input files."""
import csv
from pathlib import Path
from datetime import datetime

from .settings import DATA


def read_csv(name, folder=DATA):
    with (Path(folder) / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def parse_date(raw):
    """Read both the original ISO export and the local day-first CSV."""
    try:
        value = (raw or "").strip()
        fmt = "%Y-%m-%d" if value[:4].isdigit() else "%d-%m-%Y"
        return datetime.strptime(value, fmt).date()
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid date {raw!r}, expected YYYY-MM-DD or DD-MM-YYYY") from exc
