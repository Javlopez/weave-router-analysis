# Runbook: exercising the Weave Router

A procedure for testing the router end to end without a dashboard session, a paid plan
or a browser. Everything goes through the public API with one credential.

```bash
export WEAVE_ROUTER_KEY=...      # rk_...
export WEAVE_USER_EMAIL=...
export WEAVE_USER_NAME=...
```

Run the whole thing:

```bash
python3 runbook/runbook.py all
```

The script prints one section per area. Each command below is a section you can run on
its own.

## 1. Catalog: what can this organization serve at all?

```bash
python3 runbook/runbook.py catalog
```

`GET /v1/router/models` returns every model the router supports (115 at the time of
writing), with the providers that can serve it and the price. `GET /v1/models` returns
only the Claude models, which is a different and much smaller set.

The useful part is the second column: it asks for each model and reports which one
answered. A model is pinnable when the answer equals the request.

| Requested | Served | Pinnable |
|---|---|---|
| `qwen/qwen3-coder-next` | `qwen/qwen3-coder-next` | yes |
| `deepseek/deepseek-v4-flash` | `deepseek/deepseek-v4-flash` | yes |
| `minimax/minimax-m3.1-flash` | `minimax/minimax-m3.1-flash` | yes |
| `z-ai/glm-5.2` | `z-ai/glm-5.2` | yes |
| `minimax/minimax-m4` | `minimax/minimax-m3.1-flash` | no |
| `claude-sonnet-5-5` | `minimax/minimax-m3.1-flash` | no |
| `claude-haiku-5-5` | `minimax/minimax-m3.1-flash` | no |
| `gpt-6-luna` | `minimax/minimax-m3.1-flash` | no |

The criterion is the organization's servable set, not the provider and not the price.
A model that is in the catalog can still be unservable for your organization.

## 2. Policy: what does the router decide?

```bash
python3 runbook/runbook.py policy
```

`POST /v1/route` returns the decision without calling the provider:

```json
{"effort":"","model":"minimax/minimax-m3.1-flash","provider":"fireworks",
 "reason":"hmm_policy(group=medium,arm=minimax/minimax-m3.1-flash,fallback_depth=0)"}
```

Fields: `model`, `provider`, `effort`, `reason`. The `reason` carries the policy name, the
difficulty group and the chosen arm.

Two turn shapes matter, because the router classifies them differently:

- A **classifier turn**: no tools, `max_tokens <= 256`, at most 3 messages. Cheap
  side-calls (title generation, security monitors, compaction) land here.
- An **agent turn**: has tools, or a larger `max_tokens`, or more messages.

Measured on one organization:

| Prompt | Group | Routed model | Served model | Cost |
|---|---|---|---|---|
| "say OK" | low | `minimax/minimax-m3.1-flash` | `minimax/minimax-m3.1-flash` | $0.000016 |
| "Explain the CEL validation rules..." | medium | `minimax/minimax-m3.1-flash` | `deepseek/deepseek-v4.1-flash` | $0.001988 |
| "Implement a Go function..." | medium | `minimax/minimax-m3.1-flash` | `minimax/minimax-m3.1-flash` | $0.004623 |
| "Find the race condition..." | high | `minimax/minimax-m3.1-flash` | `minimax/minimax-m3.1-flash` | $0.001735 |

The classifier separates the difficulties, but the arm chosen stayed the same across
`low`, `medium` and `high` on that day.

Note the second row: `/v1/route` predicted one model and the router served another.
See section 6.

## 3. Pinning: does asking for a model pin it?

```bash
python3 runbook/runbook.py pinning
```

Send `X-Weave-Model-Passthrough: 1` with the model in the request body. The model is
served as-is when the organization can serve it, and routed instead when it cannot.

Nothing in the response says a substitution happened. `x-router-model` names the model
that served; nothing names the model that was asked for. A client has to compare on
every response.

An explicit pin uses a different header:

```
x-weave-force-model: <model-id>
```

Combining it with a `weave-auto` body returns 409 `routing_model_conflicts_with_force_model`.
That is correct, and it was the clearest error message in the whole product.

## 4. Health: which upstreams are actually up?

```bash
python3 runbook/runbook.py health
```

One request per model, status code only. At the time of writing `z-ai/glm-5.2` returned
502 "Upstream call failed" while the others were 200. The router does not name the
broken upstream; you find out by asking for it.

## 5. Cost: what does a turn cost?

```bash
python3 runbook/runbook.py cost
```

`x-router-cost-usd`, `x-router-cost-input-usd` and `x-router-cost-output-usd` are the
only place the real spend appears. Both harnesses report `cost: 0` in their own UI.

| Approx. input tokens | Input | Output | Total |
|---|---|---|---|
| 1,000 | $0.0000787 | $0.0001062 | $0.0001849 |
| 5,000 | $0.0003787 | $0.0001530 | $0.0005317 |
| 20,000 | $0.0015049 | $0.0001350 | $0.0016399 |
| 60,000 | $0.0045300 | $0.0001428 | $0.0046728 |

Input tokens dominate, and they scale linearly with the context you carry. Output is
nearly flat because the reply length did not change. A cheap model makes long contexts
affordable; it does not make turns free.

## 6. Route versus served

Call `POST /v1/route` and `POST /v1/messages` with the same body and compare.

Repeated four times with the same body:

```
1: route=minimax/minimax-m3.1-flash  served=minimax/minimax-m3.1-flash  match
2: route=minimax/minimax-m3.1-flash  served=minimax/minimax-m3.1-flash  match
3: route=minimax/minimax-m3.1-flash  served=deepseek/deepseek-v4.1-flash MISMATCH
4: route=minimax/minimax-m3.1-flash  served=minimax/minimax-m3.1-flash  match
```

The mismatching call carried no `x-router-fallback-from`, so it was not a failover that
the header describes. The same request served a different model without any signal.

This matters for anything built on top of `/v1/route`: it is a preview, not a
guarantee.

## 7. A full agent task

The catalog and policy probes above are single turns. To test the router on real work,
run an agent task twice: once through the router, once with the router off.

```bash
# with the router
cd /path/to/repo && claude

# without it
cd /path/to/repo
npx @weave-os/router off --claude --scope project
claude
```

Use a task with a verifiable output. A Kubernetes operator task works well: define a
CRD with CEL validation, then apply the generated CRD to a cluster and check that each
rule rejects what it should and accepts what it should.

Two things worth recording for every run:

- The model that served, from `x-router-model` in the session logs, or from the
  `message.model` field in Claude Code's `.jsonl`.
- The cost, from `x-router-cost-usd`, since the harness reports zero.

## Timing and failure notes

- The shared router returns 502 for some model and prompt combinations. Retry with
  backoff before concluding that a model is down; the runbook does this three times.
- `/v1/route` is cheaper than a real call and does not consume inference credits, so it
  is the right tool for a quick probe.
- Requests carry a six-hour allowance window per seat. When it runs out you get 402
  with "Weave credits are turned off for your organization", which reads like a
  configuration problem rather than an exhausted window.
