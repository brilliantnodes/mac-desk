#!/usr/bin/env python3
"""Deploy the version 2 try desk: one contracts/mac_desk_v2.py on GenLayer Studio where visitors open their own deals.

    LIVE_KEY_DIR=... /tmp/venv-live/bin/python tools/deploy_try_v2.py

Writes config/try-v2.json and points web/src/config.js (TRY_V2_ADDRESS) at the new address.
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
code = (ROOT / "contracts" / "mac_desk_v2.py").read_text()
S.make_accounts("md-try-v2", ["deployer"], fund=5)
tx, addr, r = S.deploy("deployer", code, [])
log(f"v2 try desk at {addr} ({r.get('status')} / {r.get('execution')})")
if r.get("execution") != "SUCCESS":
    sys.exit(1)
(ROOT / "config").mkdir(exist_ok=True)
(ROOT / "config" / "try-v2.json").write_text(json.dumps({"address": addr, "tx": tx, "deployed": utc(), "code": "contracts/mac_desk_v2.py",
                                                         "code_sha256": hashlib.sha256(code.encode()).hexdigest()}, indent=1))
cfg = ROOT / "web" / "src" / "config.js"
cfg.write_text(re.sub(r'export const TRY_V2_ADDRESS = "[^"]*";', f'export const TRY_V2_ADDRESS = "{addr}";', cfg.read_text()))
print(addr)
