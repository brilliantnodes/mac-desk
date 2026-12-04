#!/usr/bin/env python3
"""Deploy the try desk: one MacDesk contract on GenLayer Studio where visitors open their own deals.

    LIVE_KEY_DIR=/home/claude/ic-keys-macdesk /home/claude/live-venv/bin/python tools/deploy_try.py

Writes config/try.json and points web/src/config.js at the new address.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
code = (ROOT / "contracts" / "mac_desk.py").read_text()
S.make_accounts("md-try", ["deployer"], fund=5)
tx, addr, r = S.deploy("deployer", code, [])
log(f"try desk at {addr} ({r.get('status')} / {r.get('execution')})")
if r.get("execution") != "SUCCESS":
    sys.exit(1)
(ROOT / "config").mkdir(exist_ok=True)
(ROOT / "config" / "try.json").write_text(json.dumps({"address": addr, "tx": tx, "deployed": utc(), "code_sha256": hashlib.sha256(code.encode()).hexdigest()}, indent=1))
cfg = ROOT / "web" / "src" / "config.js"
cfg.write_text(re.sub(r'export const TRY_ADDRESS = "[^"]*";', f'export const TRY_ADDRESS = "{addr}";', cfg.read_text()))
print(addr)
