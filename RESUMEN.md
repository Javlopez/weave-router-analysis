# Weave Router: resumen de hallazgos

Prueba realizada entre el 9 y el 10 de diciembre de 2026.
Instalación: Claude Code v2.1.340 y OpenCode v2.5.0, plan Max de Weave (mes gratis).
Tarea de prueba: implementar el `PostgresClusterSpec` de un operador de Kubernetes con
reglas de validación CEL, sobre un esqueleto de kubebuilder v4.

El archivo `NOTES.md` tiene los 37 puntos en inglés, con el detalle técnico.
Este es el resumen.

---

## 1. Qué es realmente el producto

Un proxy que se pone delante del arnés de programación (Claude Code, Codex, OpenCode,
Copilot) y decide qué modelo atiende cada petición. Cada arnés habla con el router,
el router elige el modelo y traduce la petición.

No es un intercambiador de modelos dentro de cada herramienta. El control de la
elección vive en el arnés, y cada arnés lo expone de forma distinta.

| | Claude Code | OpenCode |
|---|---|---|
| Selector de modelos | El tuyo, incluidos los que no son Claude | Solo `weave/auto` |
| Fijar un modelo | Sí, con `--model` | No: `Invalid model reference` |
| Ver el modelo real | No (solo `weave-auto[1m]`) | No (guarda siempre `"auto"`) |

**Consecuencia:** el ahorro de 40% que anuncian depende del arnés. Desde OpenCode toda
petición pasa por la política automática y aterriza en el modelo barato. Desde Claude
Code tú eliges y el router obedece.

## 2. La decisión de ruteo (lo que nadie documenta)

El router responde cabeceras de diagnóstico que no están en ninguna página:

```
x-router-decision: hmm_policy:tool_execution(group=low,arm=minimax/minimax-m3.1-flash,fallback_depth=0)
x-router-model:    minimax/minimax-m3.1-flash
x-router-provider: fireworks
x-router-cost-usd: 0.000012165
```

- El clasificador de dificultad **sí funciona**: "good morning" fue `group=low` y el
  prompt de CEL fue `group=medium`.
- Pero el grupo **no cambia el modelo**: los dos casos eligieron `minimax/minimax-m3.1-flash`.
- La política que corre es `hmm_policy`, la misma HMM congelada que documentan para la
  versión de código abierto. Corre igual en el servicio hospedado.
- **Pedir un modelo no lo fija**: pedí `minimax/minimax-m4` tres veces y recibí
  `minimax/min3.1-flash` las tres. El router sustituye en silencio y reporta el
  modelo sustituido.

No hay API para consultar el historial de decisiones: probé `/v1/reports`,
`/v1/router/decisions`, `/v1/decisions`, `/v1/usage`, `/v1/usage/router` y `/reports`.
Todas dan 404 o redirigen al panel web.

## 3. El resultado de la tarea: el router acertó

El modelo que eligió el router (`minimax/minimax-m3.1-flash`) escribió el spec completo
con las tres reglas de CEL, los printcolumns y 153 líneas de tests de envtest.

**Verificado contra el API server real**, no contra lo que dijo el modelo:

| Prueba | Resultado |
|---|---|
| `version: "15"` (fuera del enum) | rechazado |
| `instances: 6` (máximo 5) | rechazado |
| reducir 10Gi a 5Gi | rechazado: *"storage.size can only grow"* |
| crecer 10Gi a 20Gi | aceptado |
| cambiar `version` | rechazado: *"version is immutable"* |
| cambiar `storageClassName` | rechazado |
| agregar o quitar `storageClassName` | rechazado |

Las seis se comportaron como se especificaron.

## 4. La comparación con Sonnet (control)

La misma tarea, en otro worktree, con el router apagado y Sonnet 5.5 directo:

| | Router (minimax-m3.1-flash) | Control (Sonnet 5.5) |
|---|---|---|
| Escribió el código | Sí | Sí |
| CEL correcto | Sí | Sí |
| Generó el CRD | **Sí, sin que nadie se lo pidiera** | **No**, 3 llamadas denegadas |
| Tests de envtest | 153 líneas, 8 casos | Ninguno |
| Turnos | 126 | 8 |
| Tokens de salida | 25,715 | 4,436 |
| Costo | ~$0.0002 por llamada | **$0.192354** |

El control falló **por permisos, no por capacidad**: el sistema denegó tres llamadas a
`make manifests` y Sonnet se detuvo con *"I couldn't do the second half of this"*. Lo
reportó con honestidad y dijo qué comando correr. Después de correrlo yo, su CRD pasó
las mismas seis pruebas. Funcionalmente equivalentes.

Diferencias de implementación, sin efecto funcional: el router puso las reglas de
`storage` en el spec y Sonnet en el struct `storage`; `storageClassName` es `string` en
uno y `*string` en el otro.

**La cifra real:** $0.192 contra ~$0.0002 por llamada. Son tres órdenes de magnitud, no
40%. Con la advertencia de que los $0.192 son a precio de lista y con tu suscripción
Claude Pro no los pagas; el router sí.

## 5. Installation y configuración (13 puntos)

- El instalador sin `--scope` escribe en la config de usuario: el primer intento
  redirigió todo tu Claude Code, no solo un proyecto.
- Pone `CLAUDE_CODE_AUTO_MODE_SERVER=0`, lo que apaga la revisión de seguridad del modo
  automático. No lo dice en ningún momento.
- Agrega `Co-Authored-By: Weave Router` a los commits, por defecto (opt-out).
- `status --claude` sin `--scope project` dice "not set up" en un proyecto donde sí
  está instalado. Parece que falló cuando no.
- `status` no reporta el estado de OpenCode. Y dice "no routed turn yet" después de 39
  peticiones, porque lee la config guardada, no el historial.
- `status` falló con HTTP 403 al cargar las suscripciones.
- `models --claude` lista los ~120 modelos soportados pero no cuáles tiene tu
  organización activados.
- "Purchase subscription" no abre el pago: te devuelve al asistente de configuración.
- El instalador exige OpenCode v2, pero npm `latest` sigue en 1.19.6 mientras GitHub
  publicó v2.5.0. Los dos canales están desfasados.
- `login --opencode` no existe: solo acepta `--claude`, `--codex` y `--copilot`.
- El instalador de OpenCode exige jq 1.6+ y lo descarga si falta.
- La clave del router va en el `ANTHROPIC_BASE_URL` del `.claude/settings.json`
  **versionado**. Si subes ese repo, la clave viaja en el commit. Debería ir en
  `settings.local.json`, que está en `.gitignore`.

## 6. Facturación y organizaciones (10 puntos)

- El panel dice "2 engineers seen" y eres tú solo: las dos instalaciones te
  identificaron con `s.javier.lopez@` y `sjavierlopez@`. Gmail ignora los puntos,
  Weave no. Infla el conteo de asientos y lo que se cobra por usuario.
- La clave del router decide a qué organización se imputa la petición, y el error no lo
  dice. Dos claves con el mismo correo Gmail dieron resultados distintos.
- Una instalación a nivel de usuario y una a nivel de proyecto pueden apuntar a
  organizaciones distintas sin avisar.
- Todo se pagaba con tu suscripción Claude Pro (39 peticiones, $0.00 de crédito, modelos
  solo de Claude) y ni el instalador ni Claude Code lo decían.
- La pestaña Subscriptions decía "Claude Code: Not connected" mientras 39 peticiones
  iban a `claude-sonnet-5-5`.
- La pestaña Models muestra los 115 modelos activados y el router solo usaba Claude.
  Nadie explica por qué.
- Los créditos de Weave vienen apagados por defecto en las instalaciones nuevas.
- `/force-model` sin argumento no lo maneja el router: Claude Code lo carga como skill
  sin instrucciones y el modelo busca un `SKILL.md` de Codex en disco.
- `/force-model` con un modelo no disponible da un mensaje bueno, pero pide "Ask an
  admin" cuando el admin eres tú.

## 7. Lo que el usuario no puede ver (8 puntos)

- El banner solo dice `weave-auto[1m]`. El modelo real sale del `.jsonl` de Claude Code
  (`message.model`) o de la base SQLite de OpenCode.
- OpenCode nunca guarda el modelo real: cada mensaje queda como
  `{"id": "auto", "providerID": "weave"}`.
- Ambos arneses reportan costo `0`, aunque el router sí calcula el gasto real
  (~$0.00001 por respuesta trivial, ~$0.00018 por una larga). Los tokens de entrada
  cuestan casi nada en este modelo; el costo está en la salida.
- `z-ai/glm-5.2` da 502 mientras `qwen/qwen3-coder-next` y `deepseek/deepseek-v4-flash`
  funcionan con la misma clave. El router no dice qué proveedor está caído.
- Un prompt que clasifica como `medium` falla con 502 y el mismo prompt como `low`
  funciona. El fallo depende del modelo sorteado, no del prompt.
- El router sustituye el modelo cuando la petición viene de OpenCode, pero respeta el
  pin cuando viene de Claude Code. Mismo `claude-opus-5-5` solicitado: vía Claude Code
  sirvió Opus ($0.080434); vía curl directo se reescribió a `minimax-m3.1-flash`. La
  diferencia es la forma de la petición que manda el SDK, no las cabeceras.
- Escribí "good morning" esperando un saludo. El agente leyó el repo entero por su
  cuenta: 32 mensajes, 30 llamadas a herramientas, editó archivos sin que nadie se lo
  pidiera y acabó con un informe de estado. El prompt estaba vacío, así que puede ser
  correcto, pero no es un comportamiento evidente.
- Con un prompt de resumen el agente leyó 12 archivos y escribió un resumen preciso,
  incluyendo un aviso propio de que `.claude/settings.local.json` tiene una clave real
  en texto plano. `minimax-m3.1-flash` es bueno en lo que más hace un agente: leer y
  resumir.

## 8. Lo que sí funciona bien

- El mensaje de error de créditos apagados es excelente: dice qué pasa, dónde
  arreglarlo y da la URL.
- El clasificador de dificultad acierta (`low` vs `medium`).
- El modelo flash escribió CEL correcto a la primera, verificado contra un API server
  real.
- El agente corrió los generadores, escribió los tests y verificó el resultado sin que
  se lo pidieran. El control, con un modelo de punta, no pudo por un bloqueo de
  permisos.

## 9. Propuestas para la respuesta

1. **Un comando `weave router explain`** que imprima grupo, modelo, proveedor y costo
   de la última decisión. Hoy eso solo existe en cabeceras que nadie documenta.
2. **Un selector de modelo real en OpenCode.** El pin no funciona y es el arnés que
   Weave recomienda para el plan Max.
3. **Mostrar el modelo que respondió en la interfaz**, en los dos arneses.
4. **No sustituir en silencio.** Si pides un modelo y te dan otro, dilo.
5. **Mostrar el costo por paso.** Venden ahorro y el arnés muestra cero.
6. **Un aviso al instalar** cuando se apaga la revisión de seguridad del modo automático
   y cuando se añade la atribución a los commits.
7. **Un error que diga a qué organización pertenece la clave.**
8. **Modo sombra**: durante una semana, registrar qué modelo habría elegido y comparar
   con lo que hizo el de punta en tu propio repositorio.

## 10. Advertencias

- OpenCode y el router envían tu código a proveedores de modelos abiertos. No usarlo
  en repositorios con secretos o datos sensibles.
- La instalación a nivel de usuario de OpenCode aplica a todos tus proyectos.
- El mes gratis de Max son 30 días; después son 10 USD por asiento y por mes.
