"""Extract literal constraints from the original input. Never infer a missing week."""
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import pycountry

from runway.forecast import START, WEEKS

from .accounts import ALIASES, COUNTRY, OPTIONS

MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun[e]?|jul[y]?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE = re.compile(rf"\b(?:\d{{4}}-\d\d-\d\d|{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?|\d{{1,2}}\s+{MONTH}(?:,?\s+\d{{4}})?)\b", re.I)
WEEK = re.compile(r"\b(?:week|wk|w)\s*#?\s*(-?\d+(?:\.\d+)?)\b", re.I)
LIMITS = f"Choose a week from 1 to {WEEKS}."


def date_week(raw):
    if raw[:4].isdigit():
        day = date.fromisoformat(raw)
    else:
        parts = raw.replace(",", "").split()
        if parts[0][0].isdigit():
            parts[0], parts[1] = parts[1], parts[0]
        day = date(int(parts[2]) if len(parts) == 3 else START.year,
                   datetime.strptime(parts[0][:3], "%b").month, int(re.match(r"\d+", parts[1])[0]))
    if not START <= day <= START + timedelta(weeks=WEEKS - 1, days=4):
        raise ValueError(f"{day} is outside this forecast. {LIMITS}")
    if day.weekday() != 4:
        raise ValueError(f"{day} is not a Friday. Please choose a Friday closing date.")
    return (day - START).days // 7 + 1


@dataclass
class Scope:
    countries: list[str]
    week: int | None


# ISO names are literal entity constraints. Validate them even if the model
# only selected a tool for the recognized half of a comparison.
ISO_NAMES = {name.lower() for country in pycountry.countries
             for name in (country.name, getattr(country, "common_name", country.name))}
LOCATIONS = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(ISO_NAMES, key=len, reverse=True))) + r")\b", re.I)


def extract(question, *, target=False):
    if any(location.lower() not in ALIASES for location in LOCATIONS.findall(question)):
        raise ValueError(f"Unknown subsidiary. Choose {OPTIONS}.")
    countries = list(dict.fromkeys(ALIASES[m.lower()] for m in COUNTRY.findall(question)))
    weeks = set()
    for token in WEEK.findall(question):
        if not token.isdigit() or not 1 <= int(token) <= WEEKS:
            raise ValueError(LIMITS)
        weeks.add(int(token))
    if re.search(r"\bweeks?\s*\d+\s*(?:and|to|through|,|-)\s*\d", question, re.I):
        raise ValueError("Please request one week at a time.")
    if not target:
        weeks.update(date_week(raw) for raw in DATE.findall(question))
    if re.search(r"\d+/\d+/\d+", question):
        raise ValueError("Use an unambiguous date.")
    if len(weeks) > 1:
        raise ValueError("The dates or weeks disagree. Please choose one week.")
    return Scope(countries, next(iter(weeks), None))
