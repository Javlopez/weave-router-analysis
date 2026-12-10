# Weave Router — hands-on analysis

Real testing of the [Weave Router](https://weaveos.com) (weavemax.com) with Claude Code
v2.1.340 and OpenCode v2.5.0, on the Weave Max plan during the free month.

Everything here came from running the product, not from reading its documentation. The
cost figures come from the `x-router-*` response headers the router returns and nobody
documents.

## What was tested

A real Kubernetes operator task: implement `PostgresClusterSpec` with CEL validation
rules on a kubebuilder v4 scaffold, generate the CRD, and write the envtest suite.

The same task was run twice:

- **With the router**: the router chose the model.
- **Without the router** (control): Claude Sonnet 5.5 direct to Anthropic.

## Results in one paragraph

Both produced equivalent code, and both implementations passed the same six validations
against a live API server. The control **could not** run the generators, because the
permission system denied three Bash calls. The model the router chose ran them without
being asked.

Cost: **$0.192354** for the control (Sonnet 5.5, list price) against **~$0.015 per
router call** on a realistic agent turn (40k tokens of context plus a reply). That is
more than 10x, not 40%.

A caveat on the router figure: the per-call cost depends almost entirely on context
length. A trivial reply costs $0.000012; a turn carrying 40k tokens of repo context
costs $0.015, because input tokens dominate. The cheap-output model makes long contexts
affordable, not turns free.

## Documents

| File | Contents |
|---|---|
| [`NOTES.md`](NOTES.md) | The 37 observations, grouped by topic, with verbatim quotes |
| [`findings/friction-log.md`](findings/friction-log.md) | Every error message and misbehaviour, quoted |
| [`findings/cel-implementations/`](findings/cel-implementations) | Both CEL implementations, side by side |
| [`data/`](data) | Raw measurements as JSON: headers, costs, pinning results |
| [`probe.py`](probe.py) | Reproduces the measurements, including per-session cost; reads the key from the environment |
| [`runbook/runbook.py`](runbook/runbook.py) | Full exercise of the router: catalog, policy, pinning, upstream health, cost |

## The six main findings

1. **Pinning needs two things: the `X-Weave-Model-Passthrough: 1` header and a model
   the organization can serve.** With the header, `qwen/qwen3-coder-next` or
   `deepseek/deepseek-v4-flash` get you exactly those, while `minimax/minimax-m4`,
   `claude-sonnet-5-5` or `gpt-6-luna` get you `minimax/minimax-m3.1-flash` instead,
   with nothing in the response saying so. Without the header, even a servable model is
   routed on a real agent turn. The installer sets the header for Claude Code but not
   for OpenCode, which is why `opencode run --model` could never pin (fix proposed in
   [weave-os/router#2970](https://github.com/weave-os/router/pull/2970)).
2. **`POST /v1/route` is the cheapest way to see what the router will do**, and it does
   not call the provider. But in its default (full) mode it does not run the turn loop
   the real request goes through, so it can predict a different model than the one
   served. See [Corrections](#corrections-after-reading-the-source).
3. **The routing decision exists only in undocumented headers.**
   `x-router-decision: hmm_policy:tool_execution(group=low,arm=minimax/minimax-m3.1-flash)`.
   The difficulty classifier works (`low` vs `medium`), but the group does not change the
   model. There is no API for the decision history: six routes probed, all 404.
4. **The installer does not announce what it changes.** It adds `Co-Authored-By` to
   commits, and without `--scope` reroutes all of your Claude Code. It also used to set
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` (the auto-mode safety check); that was reverted in
   [weave-os/router#2865](https://github.com/weave-os/router/pull/2865) (merged
   2026-12-08), which also removes the installer-written value on reinstall.
5. **The key decides which organization gets billed, and the error does not say so.**
   Two keys with the same Gmail address (with and without dots) pointed at different
   organizations. The dashboard counted "2 engineers" when there was one.
6. **The harness reports cost 0** even though the router computes the real spend. They
   sell savings and the customer cannot check the claim.

## Corrections after reading the source

The first write-up was based only on black-box testing. Reading the router source
(it is open source) and re-testing changed three conclusions:

- **Short test calls are misleading.** A turn with no tools, `max_tokens` of 256 or
  less and at most 3 messages is treated as a classifier turn, and the router serves
  the requested model as-is, header or not. A `curl` with "say OK" therefore makes
  pinning look like it works everywhere. Only real agent turns (with tools) show the
  routing behaviour. Measured through OpenCode with a tool-using prompt:

  | Config | Requested | Served |
  |---|---|---|
  | Model declared, no passthrough header | `qwen/qwen3-coder-next` | `minimax/minimax-m3.1-flash` |
  | Model declared + `X-Weave-Model-Passthrough: 1` | `qwen/qwen3-coder-next` | `qwen/qwen3-coder-next` |
  | `weave/auto` + header | `auto` | `minimax/minimax-m3.1-flash` |

- **Claude Code vs OpenCode is not about the SDK request shape.** Earlier I wrote that
  the router honoured Claude Code's pin because of the request shape the SDK sends.
  The real difference is what the installer gives each client: Claude Code gets
  `X-Weave-Model-Passthrough: 1` in `ANTHROPIC_CUSTOM_HEADERS` (and forwards its own
  Claude login, which is what makes Claude models servable here); Codex has its own
  native model pin; OpenCode gets neither.
- **The `/v1/route` mismatch has a cause.** The full `/v1/route` path calls the
  routing function directly and skips the turn loop, so it does not see session pins,
  per-turn policy context or the task domain. The compact mode goes through the turn
  loop in decision-only mode. That is why the preview and the served arm can diverge.

There is also a per-session endpoint I had missed: `GET /v1/sessions/:session_id/cost`
(with `X-Weave-Router-Key`) returns `context_snapshot.requested_model` and
`served_model`. OpenCode's own session id (`ses_...`) works as the session id. It is the
easiest way to check what actually served a session.

## Upstream

What came out of this analysis on [weave-os/router](https://github.com/weave-os/router):

| | Item | State |
|---|---|---|
| Issue | [#2956](https://github.com/weave-os/router/issues/2956) A passthrough request for a model the org cannot serve is silently replaced | closed |
| Issue | [#2957](https://github.com/weave-os/router/issues/2957) `POST /v1/route` can predict a different model than the one served | open; docs PR [#2961](https://github.com/weave-os/router/pull/2961) by another contributor |
| Issue | [#2958](https://github.com/weave-os/router/issues/2958) OpenCode: `status` omits it and `opencode run --model` cannot reach a router model | open; status row in [#2960](https://github.com/weave-os/router/pull/2960) / [#2962](https://github.com/weave-os/router/pull/2962) by other contributors |
| PR | [#2970](https://github.com/weave-os/router/pull/2970) Honor `opencode --model weave/<model>` via passthrough | open |

## Detail on each finding

In [`NOTES.md`](NOTES.md), with the context of how each piece of data was obtained, and
in [`findings/friction-log.md`](findings/friction-log.md) for the quoted error messages.

## Reproducing

```bash
export WEAVE_ROUTER_KEY=...       # rk_...
export WEAVE_USER_EMAIL=...
export WEAVE_USER_NAME=...

python3 probe.py models           # which model answers each prompt length
python3 probe.py pin minimax/minimax-m4   # does asking for a model pin it? (sends passthrough)
python3 probe.py cost "your prompt"        # cost of one call, with the headers
python3 probe.py session ses_...           # requested vs served model for a session
```

The runbook does the same in one pass and prints tables:

```bash
python3 runbook/runbook.py all
```

```
## Catalog
  requested                          served                             pinnable
  qwen/qwen3-coder-next              qwen/qwen3-coder-next              yes
  deepseek/deepseek-v4-flash         deepseek/deepseek-v4-flash         yes
  minimax/minimax-m3.1-flash         minimax/minimax-m3.1-flash         yes
  minimax/minimax-m4                 minimax/minimax-m3.1-flash         NO
  claude-sonnet-5-5                  minimax/minimax-m3.1-flash         NO
  gpt-6-luna                         minimax/minimax-m3.1-flash         NO
```

## Warnings

- OpenCode and the router send your code to open-source model providers. Do not use them
  on repositories with secrets or sensitive data.
- The user-scope OpenCode install applies to all your projects.
- The Max free month is 30 days; after that it is $10 per seat per month.
- No router key or Weave credential is in this repository. Every sensitive value is read
  from an environment variable.
