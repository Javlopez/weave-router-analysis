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
| [`probe.py`](probe.py) | Reproduces the measurements; reads the key from the environment |

## The seven main findings

1. **Asking for a model does not pin it.** I requested `minimax/minimax-m4` three times
   and got `minimax/minimax-m3.1-flash` every time. The router substitutes silently and
   reports the substituted model.
2. **The choice lives in the harness, not the router.** Claude Code accepts any model
   with `--model`, including non-Claude ones. OpenCode offers only `weave/auto` and
   rejects everything else with `Invalid model reference`.
3. **The router substitutes for OpenCode but honours the pin for Claude Code.** The
   same `claude-opus-5-5` request served Opus via Claude Code ($0.080434) and was
   rewritten to `minimax/minimax-m3.1-flash` via a direct curl. The difference is the
   request shape the SDK sends, not the headers.
4. **The routing decision exists only in undocumented headers.**
   `x-router-decision: hmm_policy:tool_execution(group=low,arm=minimax/minimax-m3.1-flash)`.
   The difficulty classifier works (`low` vs `medium`), but the group does not change the
   model. There is no API for the decision history: six routes probed, all 404.
5. **The installer does not announce what it changes.** It sets
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` (the auto-mode safety check), adds `Co-Authored-By`
   to commits, and without `--scope` reroutes all of your Claude Code.
6. **The key decides which organization gets billed, and the error does not say so.**
   Two keys with the same Gmail address (with and without dots) pointed at different
   organizations. The dashboard counted "2 engineers" when there was one.
7. **The harness reports cost 0** even though the router computes the real spend. They
   sell savings and the customer cannot check the claim.

## Detail on each finding

In [`NOTES.md`](NOTES.md), with the context of how each piece of data was obtained, and
in [`findings/friction-log.md`](findings/friction-log.md) for the quoted error messages.

## Reproducing

```bash
export WEAVE_ROUTER_KEY=...       # rk_...
export WEAVE_USER_EMAIL=...
export WEAVE_USER_NAME=...

python3 probe.py models           # which model answers each prompt length
python3 probe.py pin minimax/minimax-m4   # does asking for a model pin it?
python3 probe.py cost "your prompt"        # cost of one call, with the headers
```

## Warnings

- OpenCode and the router send your code to open-source model providers. Do not use them
  on repositories with secrets or sensitive data.
- The user-scope OpenCode install applies to all your projects.
- The Max free month is 30 days; after that it is $10 per seat per month.
- No router key or Weave credential is in this repository. Every sensitive value is read
  from an environment variable.
