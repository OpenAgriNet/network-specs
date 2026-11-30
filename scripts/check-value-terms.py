"""Offline check that every x-oan-from term a contract uses is a published one."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "api" / "external" / "index.md"
CONTRACTS = sorted((ROOT / "api" / "external").rglob("openapi.yaml"))

# The table in index.md is the list. A term the contracts use and the table
# does not name would send a provider looking for a definition that is not there.
published = set(re.findall(r"^\| `([a-zA-Z][a-zA-Z.]*)` \|", INDEX.read_text(), re.M))
if not published:
    sys.exit("check-value-terms: no term table found in api/external/index.md")

used = {}
for contract in CONTRACTS:
    for term in re.findall(r"x-oan-from:\s*([a-zA-Z][a-zA-Z.]*)", contract.read_text()):
        used.setdefault(term, []).append(contract.relative_to(ROOT).as_posix())

undocumented = {t: w for t, w in used.items() if t not in published}
if undocumented:
    for term, where in sorted(undocumented.items()):
        print(f"  {term} is used by {where[0]} and is not in the table")
    sys.exit(f"check-value-terms: {len(undocumented)} term(s) used but not published")

print(f"{len(used)} value terms used across {len(CONTRACTS)} contracts, all published. "
      f"{len(published) - len(used)} published term(s) are not used yet.")
