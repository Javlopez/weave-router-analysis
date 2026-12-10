#!/usr/bin/env python3
"""Reproduce the Weave Router measurements in this repo.

Nothing here needs the Weave dashboard. Every call goes to the router's public
API with the key read from the environment, and prints the `x-router-*`
response headers that the router does not document.

Usage:
    export WEAVE_ROUTER_KEY=...        # rk_...
    export WEAVE_USER_EMAIL=...        # the identity header the router bills to
    export WEAVE_USER_NAME=...

    python3 probe.py models            # which model answers each prompt length
    python3 probe.py pin <model-id>    # does asking for a model pin it?
    python3 probe.py cost <prompt>     # cost of one call, with the headers
    python3 probe.py session <id>      # requested vs served model for a session
"""

import json
import os
import sys
import urllib.error
import urllib.request

ROUTER = os.environ.get("WEAVE_ROUTER_URL", "https://router.weaveos.com")
KEY = os.environ.get("WEAVE_ROUTER_KEY", "")
EMAIL = os.environ.get("WEAVE_USER_EMAIL", "")
NAME = os.environ.get("WEAVE_USER_NAME", "")


def headers(app="opencode"):
    h = {
        "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "X-Weave-Router-Key": KEY,
        "X-App": app,
    }
    if EMAIL:
        h["X-Weave-User-Email"] = EMAIL
    if NAME:
        h["X-Weave-User-Name"] = NAME
    return h


def call(prompt, model="auto", max_tokens=400, app="opencode", passthrough=False):
    body = json.dumps({"model": model, "input": prompt, "max_output_tokens": max_tokens}).encode()
    h = headers(app)
    if passthrough:
        # Without this header the router routes a concrete model on agent turns.
        h["X-Weave-Model-Passthrough"] = "1"
    req = urllib.request.Request(f"{ROUTER}/v1/responses", data=body, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return dict(r.headers), json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return dict(e.headers), json.loads(raw)
        except Exception:
            return dict(e.headers), {"error": {"message": raw[:200].decode("utf-8", "replace")}}


def show(prompt, model="auto", app="opencode", passthrough=False):
    h, d = call(prompt, model=model, app=app, passthrough=passthrough)
    print(f"  requested: {model!r}  app: {app}")
    for k in sorted(h):
        if k.lower().startswith("x-router"):
            print(f"    {k}: {h[k]}")
    if "error" in d:
        print(f"    ERROR: {d['error'].get('message', '')[:100]}")
    else:
        u = d.get("usage", {})
        print(f"    served: {d.get('model')}  out_tokens: {u.get('output_tokens')}")
    return h, d


PROMPTS = [
    ("short", "say OK"),
    ("medium", "Implement CEL validation for an immutable version field in a Kubernetes CRD and explain the rule."),
]


def cmd_models():
    for label, p in PROMPTS:
        print(f"=== {label}")
        show(p)


def cmd_pin(model):
    print(f"=== asking for {model} three times")
    for _ in range(3):
        show("say OK", model=model, passthrough=True)


def cmd_session(session_id):
    # Requested vs served model for a whole session; OpenCode ids (ses_...) work.
    req = urllib.request.Request(f"{ROUTER}/v1/sessions/{session_id}/cost",
                                 headers={"X-Weave-Router-Key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}")
    snap = d.get("context_snapshot", {})
    print(f"  requested: {snap.get('requested_model')}  served: {snap.get('served_model')}")
    print(json.dumps(d, indent=2))


def cmd_cost(prompt):
    show(prompt)


if __name__ == "__main__":
    if not KEY:
        sys.exit("set WEAVE_ROUTER_KEY first")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "models"
    if cmd == "models":
        cmd_models()
    elif cmd == "pin":
        cmd_pin(sys.argv[2])
    elif cmd == "session" and len(sys.argv) > 2:
        cmd_session(sys.argv[2])
    elif cmd == "cost":
        cmd_cost(" ".join(sys.argv[2:]) or "say OK")
    else:
        sys.exit(__doc__)
