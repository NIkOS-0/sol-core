"""Scrub API keys from every JSON file under fixtures/ in place.

Usage: python scripts/scrub_fixtures.py [fixtures/]   (COINGECKO_API_KEY in env is also masked if set)
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sol_core.data.scrub import scrub  # noqa: E402

root = Path(sys.argv[1] if len(sys.argv) > 1 else "fixtures")
secrets = [s for s in [os.environ.get("COINGECKO_API_KEY", "")] if s]
for f in root.rglob("*.json"):
    f.write_text(json.dumps(scrub(json.loads(f.read_text()), secrets)))
print("scrubbed", root)
