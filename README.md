# Weave Router — análisis prático

Pruebas reales del [Weave Router](https://weaveos.com) (weavemax.com) sobre Claude Code
v2.1.340 y OpenCode v2.5.0, con el plan Max de Weave durante el mes gratis.

Todo lo que está aquí salió de ejecutar el producto, no de leer su documentación. Los
cifras de costo vienen de las cabeceras `x-router-*` que el router devuelve y que nadie
documenta.

## Qué se probó

Una tarea real de un operador de Kubernetes: implementar el `PostgresClusterSpec` con
reglas de validación CEL sobre un esqueleto de kubebuilder v4, generar el CRD y
escribir los tests de envtest.

La misma tarea se corrió dos veces:

- **Con el router**: el modelo lo eligió el router.
- **Sin el router** (control): Claude Sonnet 5.5 directo a Anthropic.

## Resultados en una línea

Los dos produjeron código equivalente y las dos implementaciones pasaron las mismas seis
validaciones contra un API server real. El control **no pudo** correr los generadores
porque el sistema de permisos le denegó tres llamadas; el modelo que eligió el router
los corrió sin que nadie se lo pidiera.

Costo: **$0.192354** el control (Sonnet 5.5, precio de lista) contra **~$0.0002 por
llamada** el router. Tres órdenes de magnitud, no 40%.

## Documentos

| Archivo | Contenido |
|---|---|
| [`RESUMEN.md`](RESUMEN.md) | Los 37 puntos de fricción, agrupados por tema, en español |
| [`NOTES.md`](NOTES.md) | El detalle técnico en inglés, con las citas textuales |
| [`findings/`](findings) | Los datos crudos: cabeceras, costos, logs |
| [`data/`](data) | Salidas de las pruebas, en JSON |

## Los siete hallazgos principales

1. **Pedir un modelo no lo fija.** Pedí `minimax/minimax-m4` tres veces y recibí
   `minimax/minimax-m3.1-flash` las tres. El router sustituye en silencio y reporta el
   modelo sustituido.
2. **El control de la elección vive en el arnés, no en el router.** Claude Code acepta
   cualquier modelo con `--model` (incluidos los que no son de Claude). OpenCode solo
   ofrece `weave/auto` y rechaza cualquier otro con `Invalid model reference`.
3. **El router sustituye desde OpenCode pero respeta el pin desde Claude Code.** El
   mismo `claude-opus-5-5` solicitado sirvió Opus vía Claude Code ($0.080434) y se
   reescribió a `minimax-m3.1-flash` vía curl directo. La diferencia es la forma de la
   petición que manda el SDK, no las cabeceras.
4. **La decisión de ruteo solo existe en cabeceras no documentadas.**
   `x-router-decision: hmm_policy:tool_execution(group=low,arm=minimax/minimax-m3.1-flash)`.
   El clasificador de dificultad funciona (`low` vs `medium`), pero el grupo no cambia
   el modelo. No hay API para consultar el historial: seis rutas probadas, todas 404.
5. **La instalación no avisa de lo que cambia.** Apaga
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` (la revisión de seguridad del modo automático),
   añade `Co-Authored-By` a los commits, y sin `--scope` redirige todo tu Claude Code.
6. **La clave decide a qué organización se cobra, y el error no lo dice.** Dos claves con
   el mismo correo Gmail (con y sin puntos) apuntaron a organizaciones distintas. El
   panel cuenta "2 engineers" cuando eres uno.
7. **El arnés reporta costo 0** aunque el router sí calcula el gasto. Venden ahorro y
   el cliente no puede verificarlo.

## Detalle de cada hallazgo

En [`RESUMEN.md`](RESUMEN.md), con el contexto de cómo se obtuvo cada dato.

## Advertencias

- OpenCode y el router envían tu código a proveedores de modelos abiertos. No usarlo
  en repositorios con secretos ni datos sensibles.
- La instalación a nivel de usuario de OpenCode aplica a todos tus proyectos.
- El mes gratis de Max son 30 días; después son 10 USD por asiento y por mes.
- Ninguna clave del router ni del router de Weave está en este repositorio. Todos los
  valores sensibles se leen de variables de entorno.
