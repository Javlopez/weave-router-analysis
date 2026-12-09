# Fricción encontrada durante la instalación

Los 37 puntos, con la cita exacta de lo que pasó. Están agrupados por tema. La versión
en inglés con más detalle técnico está en [`../NOTES.md`](../NOTES.md).

## Instalación y configuración (13)

1. **El instalador sin `--scope` escribe en la config de usuario.** El primer intento
   redirigió todo mi Claude Code, no solo el proyecto de prueba. Tuve que desinstalar
   y reinstalar con `--scope project`.
2. **Apaga la revisión de seguridad del modo automático, sin decirlo.** Pone
   `CLAUDE_CODE_AUTO_MODE_SERVER=0` en `.claude/settings.local.json`. Me enteré por un
   aviso de Claude Code en la primera sesión, no por el instalador.
3. **Agrega `Co-Authored-By: Weave Router <router@weaveos.com>` a los commits** por
   defecto. Opt-out, no opt-in. También en el cuerpo del PR.
4. **`status --claude` sin `--scope project` dice "not set up"** dentro de un proyecto
   donde sí está instalado. Parece que la instalación falló cuando no.
5. **`status` no reporta el estado de OpenCode.** Solo lista Claude Code y Codex, así
   que el objetivo que acabo de instalar es el que falta del informe.
6. **`status` dice "no routed turn yet" después de 39 peticiones.** Lee la config
   guardada, no el historial de sesión, así que no distingue una instalación viva de
   una que funciona.
7. **`status` falló con HTTP 403** al cargar las suscripciones.
8. **`models --claude` lista los ~120 modelos soportados**, no cuáles tiene mi
   organización activados. Para saberlo hay que ir al panel web.
9. **"Purchase subscription" no abre el pago.** Te devuelve al asistente de
   configuración inicial. Un usuario ya instalado tiene que rehacer el setup para
   comprar el plan.
10. **El instalador exige OpenCode v2, pero npm `latest` sigue en 1.19.6** mientras
    GitHub publicó v2.5.0 el mismo día. Los canales de publicación están desfasados. La
    v2 solo se consigue con `https://opencode.ai/v2/install`.
11. **`login --opencode` no existe.** Solo acepta `--claude`, `--codex` y `--copilot`.
    El error dice exactamente eso, así que este está bien.
12. **El instalador de OpenCode necesita jq 1.6+** y lo descarga si falta.
13. **La clave del router quedó en el `.claude/settings.json` versionado**, dentro de
    `ANTHROPIC_BASE_URL`. Si subes el repo, la clave viaja en el commit. Debería ir en
    `settings.local.json`, que está en `.gitignore`.

## Facturación y organizaciones (10)

14. **El panel dice "2 engineers seen on inference requests this month"** y soy uno
    solo. Las dos instalaciones me identificaron con `s.javier.lopez@…` y
    `sjavierlopez@…`. Gmail ignora los puntos, Weave no. Infla el conteo de
    asientos y lo que se cobra por usuario.
15. **La clave decide a qué organización se imputa la petición, y el error no lo
    dice.** Con la clave del proyecto: `HTTP 402 Weave credits are turned off for your
    organization`. Con la de usuario: `HTTP 200`. El mensaje 402 no menciona que sea
    otra organización.
16. **Una instalación a nivel de usuario y una a nivel de proyecto pueden apuntar a
    organizaciones distintas sin avisar.** El `opencode.json` del proyecto conservó la
    clave vieja y siguió fallando después de cambiar al alcance de usuario.
17. **Todo se pagaba con mi suscripción Claude Pro** (39 peticiones, $0.00 de crédito,
    solo modelos de Claude) y ni el instalador ni Claude Code lo decían.
18. **La pestaña Subscriptions decía "Claude Code: Not connected"** mientras 39
    peticiones iban a `claude-sonnet-5-5`. Mi hipótesis: el instalador pone
    `X-Weave-Model-Passthrough: 1` y el login de Claude Pro se reenvía a Anthropic.
19. **La pestaña Models muestra los 115 modelos activados** y el router solo usaba
    Claude. Nadie explica por qué.
20. **Los créditos de Weave vienen apagados** por defecto en las instalaciones nuevas.
21. **`/force-model` sin argumento no lo maneja el router.** Claude Code lo carga como
    una skill sin instrucciones; el modelo acaba buscando un `SKILL.md` de Codex en
    disco. Debería listar los modelos que puedes fijar, como hace `/list-models`.
22. **`/force-model` con un modelo no disponible da un mensaje bueno**: "Weave credits
    are turned off for your organization...". Pero dice "Ask an admin" cuando el
    admin soy yo. Debería enlazar a la configuración que lo arregla.
23. **La organización del router tiene dos usuarios** por el correo duplicado, y eso
    dispara el cobro por asiento.

## Opacidad: lo que el usuario no puede ver (8)

24. **El banner solo dice `weave-auto[1m]`.** El modelo real hay que sacarlo del
    `.jsonl` de Claude Code (`message.model`) o de la base SQLite de OpenCode.
25. **OpenCode nunca guarda el modelo real.** Cada mensaje queda como
    `{"id": "auto", "providerID": "weave"}`.
26. **Ambos arneses reportan costo `0`**, aunque el router sí calcula el gasto
    (~$0.00001 por respuesta trivial, ~$0.00018 por una larga). Los tokens de entrada
    cuestan casi nada en este modelo; el costo está en la salida.
27. **`z-ai/glm-5.2` da 502** mientras `qwen/qwen3-coder-next` y
    `deepseek/deepseek-v4-flash` funcionan con la misma clave. El router no dice qué
    proveedor está caído.
28. **Un prompt que clasifica como `medium` falla con 502** y el mismo prompt como
    `low` funciona. El fallo depende del modelo sorteado, no del prompt.
29. **El router sustituye desde OpenCode pero respeta el pin desde Claude Code.** El
    mismo `claude-opus-5-5` solicitado sirvió Opus vía Claude Code ($0.080434) y se
    reescribió a `minimax-m3.1-flash` vía curl directo. La diferencia es la forma de
    la petición que manda el SDK, no las cabeceras.
30. **Escribí "good morning" esperando un saludo** y el agente leyó el repo entero por
    su cuenta: 32 mensajes, 30 llamadas a herramientas, editó archivos sin que nadie
    se lo pidiera y acabó con un informe de estado. El prompt estaba vacío, así que
    puede ser correcto, pero no es un comportamiento evidente.
31. **No hay API para consultar el historial de decisiones.** Probé `/v1/reports`,
    `/v1/router/decisions`, `/v1/decisions`, `/v1/usage`, `/v1/usage/router` y
    `/reports`: todas dan 404 o redirigen al panel.

## Lo que sí funcionó (4)

32. **El mensaje de error de créditos apagados es excelente.** Dice qué pasa, dónde
    arreglarlo y da la URL.
33. **El clasificador de dificultad acierta**: `group=low` para un saludo,
    `group=medium` para el prompt de CEL.
34. **El modelo flash escribió CEL correcto a la primera**, verificado contra un API
    server real, y corrió los generadores y los tests sin que se lo pidieran.
35. **El control, con un modelo de punta, no pudo** por un bloqueo de permisos. Es el
    resultado más contraintuitivo de toda la prueba.
