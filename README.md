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
| [`runbook/runbook.py`](runbook/runbook.py) | Full exercise of the router: catalog, policy, pinning, upstream health, cost |

## The six main findings

1. **Pinning works only for models the organization can serve.** Requesting
   `qwen/qwen3-coder-next` or `deepseek/deepseek-v4-flash` gets you exactly those.
   Requesting `minimax/minimax-m4`, `claude-sonnet-5-5` or `gpt-6-luna` gets you
   `minimax/minimax-m3.1-flash` instead, with nothing in the response saying so. The
   criterion is the organization's servable set, not the provider or the price.
2. **`POST /v1/route` is the cheapest way to see what the router will do**, and it does
   not call the provider. It is not in the installer and I found no issue about it. But
   it does not always match what the router actually serves.
3. **The routing decision exists only in undocumented headers.**
   `x-router-decision: hmm_policy:tool_execution(group=low,arm=minimax/minimax-m3.1-flash)`.
   The difficulty classifier works (`low` vs `medium`), but the group does not change the
   model. There is no API for the decision history: six routes probed, all 404.
4. **The installer does not announce what it changes.** It sets
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` (the auto-mode safety check), adds `Co-Authored-By`
   to commits, and without `--scope` reroutes all of your Claude Code.
5. **The key decides which organization gets billed, and the error does not say so.**
   Two keys with the same Gmail address (with and without dots) pointed at different
   organizations. The dashboard counted "2 engineers" when there was one.
6. **The harness reports cost 0** even though the router computes the real spend. They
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
