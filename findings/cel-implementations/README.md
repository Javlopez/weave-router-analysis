# The two CEL implementations, compared

Both models wrote the same `PostgresClusterSpec` with the same three validation rules.
Both passed the same seven checks against a live API server.

## Where each rule lives

| Rule | Router (`minimax-m3.1-flash`) | Control (Sonnet 5.5) |
|---|---|---|
| `version` immutable | Rule on the spec: `self.version == oldSelf.version` | Same |
| `storage.size` grows only | Rule on the spec: `quantity(string(self)).compareTo(quantity(string(oldSelf)))` | Rule on the `storage` struct: `quantity(string(self.size)).compareTo(quantity(string(oldSelf.size)))` |
| `storageClassName` immutable | Rule on the spec | Rule on the `storage` struct |
| `storageClassName` type | `string` | `*string` |
| Printcolumns | Version, Instances, Ready, Phase, Age | Same |

Both placements are equivalent: the `storage` rule on the spec evaluates
`self.storage.size`, on the struct it evaluates `self.size`. The only difference is the
error message: on the spec it comes back as `spec.storage: Invalid value: ...`, on the
struct as `spec.storage.size: Invalid value: ...`.

## Verification against the API server

Generated CRD applied to the `pg-lab` cluster (minikube, Kubernetes v1.35):

| Case | Router | Control |
|---|---|---|
| `version: "15"` (outside the enum) | rejected | rejected |
| `instances: 6` (max 5) | rejected | rejected |
| shrink 10Gi to 5Gi | rejected: *"storage.size can only grow"* | rejected: *"storage.size can only be increased"* |
| grow 10Gi to 20Gi | accepted | accepted |
| change `version` 17 to 16 | rejected: *"version is immutable"* | rejected: *"version is immutable"* |
| change `storageClassName` | rejected | rejected |
| add `storageClassName` | rejected | rejected |
| remove `storageClassName` | rejected | rejected |

## The difference that does matter

It is not in the CEL, it is in what happened around it:

- The **control** could not run `make manifests`. The permission system denied three
  Bash calls and the session ended with *"I couldn't do the second half of this"*. It
  reported the gap honestly and said which command to run. Its CRD stayed as the old
  scaffold until I ran it by hand.
- The model the router chose **did** run the generators, and wrote 8 envtest cases,
  without being asked.

The cost difference between the two runs was larger than it first appears, because the
router's model was served through a flash model whose price is dominated by context
length rather than output. A trivial reply cost $0.000012; a turn carrying 40k tokens
of repo context cost $0.0152 (input $0.0146, output $0.0006). The control's single
Sonnet 5.5 run cost $0.192354 in total.

## A note on `quantity()`

The growth rule needs `quantity()` because `size` is a `resource.Quantity`. The
intermediate `string()` is required: a Quantity can be written as a plain number
(`size: 10`) and `quantity()` only accepts strings. The CEL cost budget in CRDs is
tight, so the shape of the expression matters: `quantity(string(self))` is cheaper than
any variant that converts twice.

## Files

- `router-minimax-m3.1-flash_types.go`: implementation by the model the router chose.
- `control-sonnet-5.5_types.go`: implementation by Sonnet 5.5 direct to Anthropic.
