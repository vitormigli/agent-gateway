"""Infra eval: drive scripts/deploy.sh against a running stack and measure real routing.

Prereqs: `./scripts/deploy.sh up` and `./scripts/deploy.sh release v2` (blue=v1 active,
green=v2 idle). Then:

    uv run python evals/canary_eval.py --setup "docker compose"

Writes evals/canary_results.json; `make eval` merges it into evals/results.md.
"""

import argparse
import json
import os
import subprocess
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = str(ROOT / "scripts" / "deploy.sh")


def deploy(*args: str, wait: float | None = None) -> None:
    env = dict(os.environ)
    if wait is not None:
        env["RELOAD_WAIT"] = str(wait)
    subprocess.run([DEPLOY, *args], check=True, env=env, capture_output=True)


def color_for(url: str, user: str) -> str:
    req = urllib.request.Request(url, headers={"X-User-Id": user})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)["color"]


def share(url: str, users: int, color: str) -> float:
    counts = Counter(color_for(url, f"user-{i}") for i in range(users))
    return round(100 * counts[color] / users, 2)


def active() -> str:
    state = (ROOT / os.getenv("DEPLOY_STATE", ".deploy-state")).read_text()
    return dict(line.split("=", 1) for line in state.split())["ACTIVE"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080/version")
    ap.add_argument("--users", type=int, default=2000)
    ap.add_argument("--setup", default="docker compose")
    a = ap.parse_args()

    deploy("rollback")
    old = active()
    new = "green" if old == "blue" else "blue"

    steps = []
    for name, cmd, expected in [
        ("canary 10", ("canary", "10"), 10),
        ("canary 50", ("canary", "50"), 50),
        ("rollback", ("rollback",), 0),
    ]:
        deploy(*cmd)
        steps.append(
            {"step": name, "expected_pct": expected, "observed_pct": share(a.url, a.users, new)}
        )

    deploy("canary", "50")
    sticky_colors = Counter(color_for(a.url, "user-42") for _ in range(50))
    sticky = {"user": "user-42", "requests": 50, "same_color": max(sticky_colors.values())}

    # Promote with no post-reload wait vs the default wait, then count requests on the old color.
    stale_n, by_wait = 100, []
    for wait in (0, 2):
        deploy("rollback")
        # flip back so `new` is idle again before every promote
        if active() != old:
            deploy("promote")
        deploy("promote", wait=wait)
        stale = sum(color_for(a.url, f"probe-{i}") == old for i in range(stale_n))
        by_wait.append({"wait_s": wait, "stale": stale})
        deploy("promote")  # swap back: old color active again

    steps.append(
        {"step": "promote", "expected_pct": 100, "observed_pct": 100 - by_wait[-1]["stale"]}
    )
    deploy("rollback")

    out = {
        "setup": a.setup,
        "users_per_step": a.users,
        "steps": steps,
        "sticky": sticky,
        "stale": {"requests": stale_n, "by_wait": by_wait},
    }
    (ROOT / "evals" / "canary_results.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
