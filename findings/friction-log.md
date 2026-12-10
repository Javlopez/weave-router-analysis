# Friction found during installation

Every observation, with the exact quote of what happened. Grouped by topic. The longer
write-up is in [`../NOTES.md`](../NOTES.md).

## Installation and configuration (13)

1. **The installer without `--scope` writes to the user config.** The first attempt
   rerouted all of my Claude Code, not just the test project. I had to uninstall and
   reinstall with `--scope project`.
2. **It turns off the auto-mode safety check without saying so.** It sets
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` in `.claude/settings.local.json`. I found out from
   a Claude Code notice in the first session, not from the installer. That notice also
   says the check "needs a Claude model", which means the router itself depends on a
   Claude model for Claude Code to stay safe.
   *Fixed upstream:* weave-os/router#2865 (merged 2026-12-08) stops writing the
   opt-out and removes an installer-written `"0"` on reinstall; a value the user set
   themselves is kept.
3. **It adds `Co-Authored-By: Weave Router <router@weaveos.com>` to commits** by
   default (opt-out, not opt-in). It also puts it in the pull request body.
4. **`status --claude` without `--scope project` says "not set up"** inside a project
   where it is installed. It looks like the install failed when it didn't.
5. **`status` does not report OpenCode's own state.** It lists Claude Code and Codex
   only, so the target you just installed is the one missing from the report.
   Reported as weave-os/router#2958; fixes in #2960 / #2962.
6. **`status` says "no routed turn yet" after 39 requests.** It reads the saved
   settings, not the session history, so it cannot tell a live install from a working
   one.
7. **`status` failed with HTTP 403** loading subscriptions:
   `Subscriptions  couldn't load them just now (HTTP 403)`.
8. **`models --claude` lists the ~120 supported models**, not which ones your
   organization has enabled. You have to go to the web panel to find out. The command
   says so itself: "This list is everything the router supports, not what your
   organization has turned on."
9. **"Purchase subscription" does not open a checkout.** It sends you back to the
   onboarding wizard ("How would you like to use Weave Router?"). A user who is already
   installed has to go through setup again just to buy the plan.
10. **The installer requires OpenCode v2, but npm `latest` is still 1.19.6** while GitHub
    shipped v2.5.0 the same day. The release channels are out of sync. The error is
    `OpenCode major version 2 is required; detected 1.19.6`. The v2 only comes from
    `https://opencode.ai/v2/install`.
11. **`login --opencode` does not exist.** It only accepts `--claude`, `--codex` and
    `--copilot`. The error says exactly that: `error: Use 'login claude' or 'login
    codex'.`
12. **The OpenCode installer needs jq 1.6+** and downloads it into `~/.weave/bin` if it
    is missing or too old.
13. **The router key ended up in the versioned `.claude/settings.json`**, inside
    `ANTHROPIC_BASE_URL`. If you push the repo, the key travels in the commit. It
    belongs in `settings.local.json`, which is gitignored.

## Billing and organizations (10)

14. **The dashboard says "2 engineers seen on inference requests this month"** and I am
    one person. The two installs identified me with two spellings of the same Gmail
    address (with and without dots). Gmail ignores dots, Weave does not. That inflates
    the seat count and the per-seat billing.
15. **The key decides which organization a request is billed to, and the error does not
    say so.** With the project key: `HTTP 402` and "Weave credits are turned off for
    your organization". With the user key: `HTTP 200`. The 402 message never mentions
    that it is a different organization.
16. **A user-scope install and a project-scope install can point at different
    organizations without saying so.** The project's `opencode.json` kept the old key
    and kept failing after I switched to the user scope.
17. **Everything was being paid by my Claude Pro subscription**: 39 requests, $0.00 in
    credits, $0.00 in cost, Claude models only. Neither the installer nor Claude Code
    said so.
18. **The Subscriptions tab said "Claude Code: Not connected"** while 39 requests went
    to `claude-sonnet-5-5`. My guess: the installer sets
    `X-Weave-Model-Passthrough: 1` and the Claude Pro login gets forwarded to Anthropic.
19. **The Models tab shows all 115 models enabled** and the router only ever picked
    Claude. Nothing explains why. A line like "your requests are funded by Claude Pro,
    so only Anthropic models are routable" would fix it.
20. **Weave credits are off by default** on new installations. The router's own docs
    call the setting `weave_credit_inference_enabled`.
21. **`/force-model` with no argument is not handled by the router.** Claude Code loads
    it as a skill with no instructions, and the model ends up looking on disk for a
    Codex `SKILL.md` that runs `scripts/emit.sh`. It should list the pinnable models,
    the way `/list-models` does.
22. **`/force-model` with an unavailable model gives a good message:** "Weave credits are
    turned off for your organization, and none of your plans or provider API keys can
    serve this request." But it says "Ask an admin to allow the provider" when I am the
    admin. It should link to the setting that fixes it.
23. **The organization has two users** because of the duplicated address, and that
    drives per-seat billing.

## Opacity: what the user cannot see (8)

24. **The banner only says `weave-auto[1m]`.** The real model has to come from Claude
    Code's `.jsonl` (`message.model`) or from OpenCode's SQLite database.
25. **OpenCode never records the real model.** Every message is stored as
    `{"id": "auto", "providerID": "weave"}`.
26. **Both harnesses report cost `0`**, even though the router computes the real spend:
    ~$0.00001 for a trivial reply, ~$0.00018 for a longer one. Input tokens cost almost
    nothing on this model (~$0.0000049); the cost is in the output, and a 100-token
    reply costs more than the whole context.
27. **`z-ai/glm-5.2` returns 502** (`Upstream call failed.`) while
    `qwen/qwen3-coder-next` and `deepseek/deepseek-v4-flash` work fine on the same key
    and endpoint. The router does not say which upstream is down.
28. **A prompt that classifies as `medium` fails with 502** and the same prompt as `low`
    works. The failure depends on the model that was picked, not on the prompt.
29. **The router substitutes for OpenCode but honours the pin for Claude Code.** The
    same `claude-opus-5-5` request served Opus via Claude Code ($0.080434) and was
    rewritten to `minimax/minimax-m3.1-flash` via a direct curl.
    *Corrected:* I first blamed the request shape the Claude Code SDK sends. The cause
    is what the installer configures: Claude Code sends `X-Weave-Model-Passthrough: 1`
    and its own Claude login; OpenCode sends neither. Fix proposed in
    weave-os/router#2970.
30. **I typed "good morning" expecting a greeting** and the agent read the whole repo on
    its own: 32 messages, 30 tool calls, regenerated `zz_generated.deepcopy.go` and ended
    with a project status report. The prompt was empty, so this may be fine, but it is
    not obvious behaviour.
31. **There is no self-service API for routing decisions.** I probed `/v1/reports`,
    `/v1/router/decisions`, `/v1/decisions`, `/v1/usage`, `/v1/usage/router` and
    `/reports`: all 404 or redirect to the dashboard.

## What worked well (4)

32. **The "credits are turned off" error message is excellent.** It says what is wrong,
    where to fix it, and gives the URL.
33. **The difficulty classifier gets it right**: `group=low` for a greeting, `group=medium`
    for the CEL prompt.
34. **The flash model wrote correct CEL on the first try**, verified against a live API
    server, and ran the generators and the tests without being asked.
35. **The control, running a frontier model, could not** because of a permission block.
    That was the most counterintuitive result of the whole test.
