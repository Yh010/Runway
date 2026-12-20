"""Map user-facing labels to ledger names from the opening accounts at startup."""
import re

from runway.data import read_csv


def index_accounts(rows):
    names = [row["subsidiary"] for row in rows]
    if not names or len(set(names)) != len(names):
        raise ValueError("Opening accounts must have unique subsidiary names.")
    # Omit the shared company prefix when every name has the same first word.
    prefixes = {name.partition(" ")[0] for name in names}
    prefix = names[0].partition(" ")[0] + " " if len(prefixes) == 1 else ""
    return {name.removeprefix(prefix): name for name in names}


ACCOUNTS = index_accounts(read_csv("cash_balances.csv"))
COUNTRIES = tuple(ACCOUNTS)
OPTIONS = ", ".join(COUNTRIES)
BY_NAME = {name: label for label, name in ACCOUNTS.items()}
# Synonyms are vocabulary, never a source of new accounts.
SYNONYMS = {
    "US": ("usa", "united states", "american"),
    "UK": ("united kingdom", "british"),
    "India": ("indian",),
}
ALIASES = {alias.lower(): label for label in COUNTRIES
           for alias in (label, *SYNONYMS.get(label, ()))}
COUNTRY = re.compile(r"\b(" + "|".join(map(re.escape, sorted(ALIASES, key=len, reverse=True))) + r")\b", re.I)
