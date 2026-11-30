"""Offline acceptance-record validation. Does not install, connect or approve a release."""
import json
import re
import sys
from pathlib import Path

def validate(data):
    def require(ok, msg):
        if not ok:
            raise ValueError(msg)
    require(type(data.get("schema")) is int and data.get("schema") == 1, "Unsupported schema")
    require(data.get("scope") == "AUTHORIZED_ISOLATED_TEST_ONLY", "Unexpected scope")
    require(data.get("production_approval") is False, "Production approval cannot be inferred")
    c = data["candidate"]
    require(isinstance(c["commit"], str) and re.fullmatch(r"[a-f0-9]{40}", c["commit"]), "Invalid candidate commit")
    for field in ("build_run", "artifact", "audit_run", "evidence_run"):
        require(type(c[field]) is int and c[field] > 0, "Invalid candidate reference: " + field)
    checks = data["checks"]
    require([x["id"] for x in checks] == [f"A{i}" for i in range(1,13)], "Missing, duplicate or reordered check")
    for x in checks:
        status = x["status"]
        require(status in ("NOT_RUN", "PASS_CI", "PASS_VM", "FAIL_VM", "BLOCKED"), "Unknown status")
        if status == "PASS_CI":
            require(x["id"] == "A1" and isinstance(x["evidence"], str) and bool(re.fullmatch(r"CI:[0-9]+(?:;[0-9]+)*", x["evidence"])) and x["evidence"] == f'CI:{c["build_run"]};{c["audit_run"]};{c["evidence_run"]}', "CI cannot validate physical checks")
        if status in ("PASS_VM", "FAIL_VM"):
            require(isinstance(x["os_build"], str) and bool(re.fullmatch(r"[0-9]{4,6}", x["os_build"])), "Missing Windows build")
            require(isinstance(x["evidence"], str) and bool(re.fullmatch(r"VM:[A-Za-z0-9_-]{1,80}", x["evidence"])), "Missing non-sensitive VM evidence identifier")
        if status in ("NOT_RUN", "BLOCKED"):
            require(x["evidence"] is None and x["os_build"] is None, "Unrun or blocked check has evidence")
    return {"ci_pass": sum(x["status"]=="PASS_CI" for x in checks), "vm_pass":sum(x["status"]=="PASS_VM" for x in checks), "remaining":sum(x["status"] not in ("PASS_CI","PASS_VM") for x in checks), "verdict":"RECORD STRUCTURE ONLY; EVIDENCE NOT AUTHENTICATED; NO RELEASE APPROVAL"}

if __name__ == "__main__":
    print(json.dumps(validate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=2))
