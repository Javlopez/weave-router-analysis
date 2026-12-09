# Las dos implementaciones de CEL, comparadas

Los dos modelos escribieron el mismo `PostgresClusterSpec` con las mismas tres reglas de
validación. Ambas pasaron las mismas siete comprobaciones contra un API server real.

## Dónde está cada regla

| Regla | Router (`minimax-m3.1-flash`) | Control (Sonnet 5.5) |
|---|---|---|
| `version` inmutable | Regla en el spec: `self.version == oldSelf.version` | Igual |
| `storage.size` solo crece | Regla en el spec: `quantity(string(self)).compareTo(quantity(string(oldSelf)))` | Regla en el struct `storage`: `quantity(string(self.size)).compareTo(quantity(string(oldSelf.size)))` |
| `storageClassName` inmutable | Regla en el spec | Regla en el struct `storage` |
| `storageClassName` tipo | `string` | `*string` |
| Printcolumns | Version, Instances, Ready, Phase, Age | Igual |

Ambas ubicaciones son equivalentes: la regla de `storage` en el spec se evalúa con
`self.storage.size`; en el struct, con `self.size`. El único detalle es que en el spec
el mensaje de error sale como `spec.storage: Invalid value: ...` y en el struct como
`spec.storage.size: Invalid value: ...`.

## Verificación contra el API server

Aplicado el CRD generado al clúster `pg-lab` (minikube, Kubernetes v1.35):

| Caso | Router | Control |
|---|---|---|
| `version: "15"` (fuera del enum) | rechazado | rechazado |
| `instances: 6` (máximo 5) | rechazado | rechazado |
| reducir 10Gi a 5Gi | rechazado: *"storage.size can only grow"* | rechazado: *"storage.size can only be increased"* |
| crecer 10Gi a 20Gi | aceptado | aceptado |
| cambiar `version` 17 a 16 | rechazado: *"version is immutable"* | rechazado: *"version is immutable"* |
| cambiar `storageClassName` | rechazado | rechazado |
| agregar `storageClassName` | rechazado | rechazado |
| quitar `storageClassName` | rechazado | rechazado |

## La diferencia que sí importa

No está en el CEL, sino en lo que pasó alrededor:

- El **control** no pudo correr `make manifests`. El sistema de permisos le denegó tres
  llamadas a Bash y la sesión terminó con *"I couldn't do the second half of this"*.
  Reportó el hueco con honestidad y dijo qué comando correr. Su CRD quedó como el
  esqueleto viejo hasta que lo corrí a mano.
- El modelo que eligió el router **sí corrió los generadores**, y escribió 8 casos de
  envtest, sin que nadie se lo pidiera.

## Nota sobre `quantity()`

La regla de crecimiento necesita `quantity()` porque `size` es un `resource.Quantity`.
El `string()` intermedio es necesario: una Quantity puede escribirse como número plano
(`size: 10`) y `quantity()` solo acepta cadenas. El presupuesto de costo de CEL en los
CRD es apretado, así que la forma de la expresión importa: `quantity(string(self))` es
más barata que cualquier variante que convierta dos veces.

## Archivos

- `router-minimax-m3.1-flash_types.go`: implementación del modelo que eligió el router.
- `control-sonnet-5.5_types.go`: implementación de Sonnet 5.5 directo a Anthropic.
