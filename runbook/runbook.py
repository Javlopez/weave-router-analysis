#!/usr/bin/env python3
"""Runbook: exercise the Weave Router end to end and report what it decides.

Everything here talks to the public router API. Nothing needs a paid plan, a
dashboard session or a browser. The router key is the only credential.

    export WEAVE_ROUTER_KEY=...      # rk_...
    export WEAVE_USER_EMAIL=...
    export WEAVE_USER_NAME=...

    python3 runbook.py catalog      # what can this org serve at all
    python3 runbook.py policy       # the routing decision per prompt shape
    python3 runbook.py pinning      # does asking for a model pin it
    python3 runbook.py health       # which upstreams are actually up
    python3 runbook.py cost         # what a turn costs, by context size
    python3 runbook.py all
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

ROUTER = os.environ.get("WEAVE_ROUTER_URL", "https://router.weaveos.com").rstrip("/")
KEY = os.environ.get("WEAVE_ROUTER_KEY", "")
EMAIL = os.environ.get("WEAVE_USER_EMAIL", "")
NAME = os.environ.get("WEAVE_USER_NAME", "")
APP = os.environ.get("WEAVE_APP", "opencode")


def headers(extra=None):
    h = {
        "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
        "X-Weave-Router-Key": KEY,
        "X-App": APP,
    }
    if EMAIL:
        h["X-Weave-User-Email"] = EMAIL
    if NAME:
        h["X-Weave-User-Name"] = NAME
    if extra:
        h.update(extra)
    return h


def request(method, path, body=None, extra=None, attempts=3):
    data = json.dumps(body).encode() if body is not None else None
    last = None
    for attempt in range(attempts):
        req = urllib.request.Request(f"{ROUTER}{path}", data=data, headers=headers(extra), method=method)
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.status, dict(r.headers), _json(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, dict(e.headers), _json(raw)
            except Exception:
                return e.code, dict(e.headers), {"raw": raw[:300].decode("utf-8", "replace")}
        except Exception as e:
            # Transient upstream failures are normal on a shared router. Retry, and
            # report the last failure rather than killing the runbook.
            last = e
            time.sleep(2 * (attempt + 1))
    raise last


def _json(raw):
    try:
        return json.loads(raw)
    except Exception:
        return {}


def router_headers(h):
    return {k: v for k, v in h.items() if k.lower().startswith("x-router")}


def messages(model, content, max_tokens=2000, n_msgs=1, tools=False):
    msgs = [{"role": "user", "content": content}] if n_msgs == 1 else [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"}
        for i in range(n_msgs)
    ]
    body = {"model": model, "max_tokens": max_tokens, "messages": msgs}
    if tools:
        body["tools"] = [{
            "name": "read_file",
            "description": "read a file",
            "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}},
        }]
    return body


# --------------------------------------------------------------------------- catalog

def cmd_catalog():
    """Which models this organization can serve, and which are pinned-able."""
    print("## Catalog\n")
    code, _, d = request("GET", "/v1/router/models")
    if code != 200:
        print(f"  /v1/router/models -> HTTP {code}")
        return
    models = d.get("models", [])
    print(f"  {len(models)} models in the catalog\n")

    # A model is pinnable if asking for it returns itself.
    probes = [
        "qwen/qwen3-coder-next",
        "deepseek/deepseek-v4-flash",
        "minimax/minimax-m3.1-flash",
        "minimax/minimax-m4",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
        "gpt-6-luna",
        "z-ai/glm-5.2",
    ]
    print(f"  {'requested':<34} {'served':<34} pinnable")
    print("  " + "-" * 78)
    for m in probes:
        try:
            code, h, _ = request("POST", "/v1/messages",
                                 messages(m, "say OK"), {"X-Weave-Model-Passthrough": "1"})
            served = router_headers(h).get("x-router-model", "<none>")
        except Exception as e:
            served = f"<failed: {type(e).__name__}>"
        print(f"  {m:<34} {served:<34} {'yes' if served == m else 'NO'}")


# --------------------------------------------------------------------------- policy

PROMPTS = [
    ("greeting", "say OK"),
    ("explain", "Explain the CEL validation rules in a Kubernetes CRD."),
    ("implement", "Implement a Go function that parses an ISO-8601 timestamp and returns a time.Time and an error."),
    ("debug", "Find the race condition in this double-checked locking pattern and explain why it is unsafe."),
]


def cmd_policy():
    """What the router decides, per prompt shape, and what it would actually serve."""
    print("## Routing policy\n")
    print(f"  {'prompt':<12} {'group':<9} {'routed model':<32} {'served model':<32} cost")
    print("  " + "-" * 108)
    for label, prompt in PROMPTS:
        code, _, d = request("POST", "/v1/route", messages("weave-auto", prompt))
        predicted = d.get("model", "?") if code == 200 else f"HTTP {code}"
        reason = d.get("reason", "") if code == 200 else ""
        group = reason.split("group=")[-1].split(",")[0] if "group=" in reason else "?"

        try:
            code, h, _ = request("POST", "/v1/messages", messages("weave-auto", prompt))
            rh = router_headers(h)
            served = rh.get("x-router-model", "<none>")
            cost = rh.get("x-router-cost-usd", "-")
        except Exception as e:
            served, cost = f"<failed: {type(e).__name__}>", "-"
        print(f"  {label:<12} {group:<9} {predicted:<32} {served:<32} {cost}")

    print("\n  /v1/route predicts the served model without calling the provider.")


# --------------------------------------------------------------------------- pinning

def cmd_pinning():
    """Does asking for a model pin it? Depends on whether the org can serve it."""
    print("## Pinning\n")
    code, h, _ = request("POST", "/v1/messages",
                         messages("minimax/minimax-m4", "say OK"),
                         {"X-Weave-Model-Passthrough": "1"})
    served = router_headers(h).get("x-router-model", "<none>")
    print("  requested minimax/minimax-m4 -> served", served)
    if served != "minimax/minimax-m4":
        print("  substituted: the requested model is not servable by this organization,")
        print("  so the router routes it instead. There is no header naming the")
        print("  requested model on the response, so the client has to compare.")

    print("\n  A pinned model that is servable is honoured:")
    for m in ("qwen/qwen3-coder-next", "deepseek/deepseek-v4-flash"):
        code, h, _ = request("POST", "/v1/messages",
                             messages(m, "say OK"),
                             {"X-Weave-Model-Passthrough": "1"})
        served = router_headers(h).get("x-router-model", "<none>")
        print(f"    {m:<34} -> {served}")

    print("\n  Pin and routing model conflict (409):")
    code, _, d = request("POST", "/v1/messages",
                         messages("weave-auto", "say OK"),
                         {"x-weave-force-model": "claude-opus-5-5"})
    print(f"    body weave-auto + x-weave-force-model -> HTTP {code} {d}")


# --------------------------------------------------------------------------- health

def cmd_health():
    """Which upstreams answer right now."""
    print("## Upstream health\n")
    print(f"  {'model':<36} HTTP")
    print("  " + "-" * 46)
    for m in [
        "minimax/minimax-m3.1-flash",
        "qwen/qwen3-coder-next",
        "deepseek/deepseek-v4-flash",
        "z-ai/glm-5.2",
        "gpt-6-luna",
        "claude-sonnet-5-5",
    ]:
        try:
            code, _, _ = request("POST", "/v1/messages", messages(m, "say OK"))
        except Exception as e:
            code = f"<failed: {type(e).__name__}>"
        print(f"  {m:<36} {code}")


# --------------------------------------------------------------------------- cost

def cmd_cost():
    """What a turn costs, by context size. Input tokens dominate."""
    print("## Cost by context size\n")
    filler = "x" * 4000
    print(f"  {'approx input tokens':<22} {'input $':<14} {'output $':<14} {'total $':<14}")
    print("  " + "-" * 64)
    for reps in (1, 5, 20, 60):
        content = filler * reps
        try:
            code, h, _ = request("POST", "/v1/messages", messages("weave-auto", content, max_tokens=2000))
            rh = router_headers(h)
        except Exception as e:
            rh = {"x-router-cost-input-usd": "<failed>", "x-router-cost-output-usd": "-", "x-router-cost-usd": "-"}
        print(f"  {reps * 1000:>18}      "
              f"{rh.get('x-router-cost-input-usd', '-'):<14} "
              f"{rh.get('x-router-cost-output-usd', '-'):<14} "
              f"{rh.get('x-router-cost-usd', '-'):<14}")
    print("\n  The harness reports cost 0 for every message, so this is the only")
    print("  place the real spend shows up.")


# --------------------------------------------------------------------------- main

if __name__ == "__main__":
    if not KEY:
        sys.exit("set WEAVE_ROUTER_KEY first")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    table = {
        "catalog": cmd_catalog,
        "policy": cmd_policy,
        "pinning": cmd_pinning,
        "health": cmd_health,
        "cost": cmd_cost,
    }
    if cmd == "all":
        for fn in (cmd_catalog, cmd_policy, cmd_pinning, cmd_health, cmd_cost):
            fn()
            print()
    elif cmd in table:
        table[cmd]()
    else:
        sys.exit(__doc__)
