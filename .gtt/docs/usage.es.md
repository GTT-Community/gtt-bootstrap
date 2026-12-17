# GTT Bootstrap — Guía de uso

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

GTT gobierna el contexto que guía el desarrollo asistido por IA.

El ciclo normal es:

```text
Gobierno   Contexto → Decisión → Propuesta → Decisión humana → Freeze
Trabajo    Freeze → el ADE trabaja por su cuenta → GTT observa → el trabajo continúa
```

La línea de arriba solo se recorre cuando cambia el diseño gobernado mismo:
la arquitectura, un límite, una restricción, el objetivo o el alcance de una
Epic. El trabajo ordinario nunca pasa por ella: con el diseño congelado, la
implementación no necesita aprobación.

## Flujo normal

### 1. Comenzar desde el contexto gobernado

Antes de tomar una decisión de implementación, el agente debe leer el contexto gobernado aplicable.

No se busca cargar toda la documentación en cada sesión. GTT separa deliberadamente las restricciones que deben estar siempre disponibles del contexto que solo se necesita para una tarea específica.

### 2. Trabajar en la implementación

El trabajo rutinario pertenece a la capa de implementación.

El agente puede modificar código, pruebas, pipelines e infraestructura según las reglas del proyecto.

El trabajo rutinario no necesita una entrada en la bandeja.

### 3. Detectar un cambio arquitectónico

Si una solicitud afecta una decisión arquitectónica, una tecnología, una regla de dependencias, la topología de despliegue, la observabilidad u otra decisión gobernada, no se debe modificar silenciosamente el mapa.

Escríbelo en la bandeja:

```bash
gtt idea add "<tus palabras>"            # una idea, en texto libre
gtt change --change "..." --reason "..."   # una solicitud con campos (atajo de gtt idea add --type solicitud)
gtt adr new "<título>"                    # el arquitecto redacta un borrador de ADR en gtt-domain/adr/drafts/
```

`gtt-domain/change-request.md` se retiró. Tu texto se guarda tal cual; el agente solo agrega líneas de rastro.

### 4. Proponer el cambio

El agente triagea la entrada (al iniciar la sesión, o cuando no tiene una Story en curso; una con `--now`, de inmediato) y, cuando el cambio necesita tu decisión, registra una propuesta (`PROP-NNN` en `gtt-domain/proposals/`) y un `REV` para ti. El nivel `work` se vuelve una Story sin preguntarte.

Debe explicar:

- decisión actual
- cambio solicitado
- motivo
- disparador
- alcance
- impacto
- riesgo
- alternativas
- filas afectadas del mapa arquitectónico

### 5. Decidir

La persona responsable revisa la propuesta y responde su `REV`: aceptar (prioridad normal, urgente o baja), aparcar o rechazar. En el chat («15: 1») o con `gtt answer 15 1`.

La aprobación es una decisión de gobernanza, no un detalle de implementación. El REV nunca se resuelve solo ni bloquea el trabajo. `gtt inbox` muestra cada entrada por etapa (`new`, `review`, `accepted`, `ratify`, `work`, `closed`, `parked`, `rejected`); `gtt inbox park|reopen|reject|priority REF` son tuyos.

### 6. Registrar la decisión

El cambio aprobado se convierte en un **paquete de promoción**, preparado bajo:

```text
gtt-domain/proposals/
```

— el borrador del ADR, el texto completo de cada archivo afectado bajo
`gtt-domain/context/` (incluyendo el `gtt-domain/context/stack.md` actualizado), y un
script ejecutable:

```text
gtt-domain/proposals/staged/ADR-NNN-<slug>/
```

El agente nunca lo ejecuta. Revisa el paquete y ejecútalo tú mismo desde la
raíz del proyecto:

```bash
bash .gtt/scripts/gtt-promote.sh ADR-NNN-<slug>
```

Pide una confirmación final, aplica todos los archivos afectados juntos, y
falla con claridad en lugar de dejar el mapa a medio actualizar. Solo esta
ejecución humana explícita escribe realmente en `gtt-domain/adr/` y
`gtt-domain/context/stack.md` — ver el Límite Humano de Promoción en `AGENTS.md`.

### 7. Verificar

Ejecuta los mecanismos de auditoría/check correspondientes.

El CI gate:

```text
.gtt/scripts/gtt-check-stack.sh
```

debe fallar cuando el mapa arquitectónico y las decisiones gobernadas dejan de estar sincronizados.

---

## El mapa arquitectónico

`gtt-domain/context/stack.md` proporciona siete vistas:

1. stack
2. componentes
3. despliegue
4. observabilidad
5. reglas de dependencias
6. historial de cambios del mapa
7. límites — dónde un cambio en el código significa que el diseño pudo haber cambiado, y qué tan serio es; los vigila `gtt-observe.sh`

Utiliza este mapa como primer punto de orientación arquitectónica.

Si una entrada del stack no tiene un ADR en `Locked by`, debe investigarse como una decisión no gobernada.

---

## El backlog

`gtt-domain/backlog.md` es la línea de desarrollo: Epics, Stories, foco actual y
próximo trabajo. Es un artefacto de planificación, no arquitectura — la
precedencia es contexto gobernado → ADR → backlog → implementación, y una
Story nunca sobrescribe una decisión arquitectónica.

El backlog tiene dos clases de entrada, gobernadas de forma distinta:

- **Una Epic la decides tú.** Es intención y alcance: su objetivo, qué
  incluye, dónde termina. La apruebas (`**Approved:** quién — AAAA-MM-DD`) y
  solo entonces deja de estar `Proposed`. Agregar, eliminar o cambiar
  materialmente una es tu decisión (`gtt-propose-change`, formulario 4).
- **Una Story es el plan de trabajo del agente.** El agente crea, divide,
  reescribe, implementa y cierra Stories por su cuenta. No apruebas ninguna, y
  una Story nunca es una compuerta delante del trabajo.

Las Stories no se mantienen honestas firmándolas. Lo hace GTT, observando el
trabajo (sección siguiente): si lo que una Story produce cruza un límite del
diseño que congelaste, te enteras, diga lo que diga la Story.

El trabajo que pides directamente no necesita una Epic primero. Cuando una
Story se termina se marca `Done` con `Closed` (fecha, commit o PR, tests que
pasaron), y una Epic está `Completed` solo cuando todas sus Stories están
`Done` o `Cancelled`.

**Qué Epic sigue es tu orden.** `gtt-domain/order.md` guarda tu lista de Epics (la fijas en Sonar, o con `gtt order` en la terminal;
`gtt order` solo la muestra). El agente la sigue después de lo que ya está en curso y de cualquier Epic `urgent`, salta una Epic que está
`Proposed`, depende de otra sin terminar o te espera a ti (y lo dice), y nunca escribe el archivo. Sin lista y con dos Epics listas, te pregunta una vez.

Ejecuta `.gtt/scripts/gtt-check-backlog.sh` para la integridad estructural
(IDs únicos, valores de estado válidos, una Epic aprobada lleva su objetivo y
quién la aprobó); ejecuta `gtt-audit` para reconciliar el backlog contra lo que
realmente está definido y realmente se hizo.

---

## Trabajar: el agente trabaja, GTT observa

Con el diseño congelado no estás en el ciclo del trabajo ordinario. El agente
implementa, refactoriza, prueba y commitea sin pedir permiso. El freeze no
impide que el código cambie; hace que el diseño que aprobaste sea la
autoridad.

Mientras el agente trabaja, GTT compara el proyecto con ese diseño congelado
y te avisa solo lo que importa:

```text
@gtt · Observation
⚠ OBS-0003 WARNING    B-003  package.json#kafkajs
    new dependency `kafkajs`
    guards: Stack at a glance (section 1)
    work continues
```

| Nivel | Qué significa para ti |
|---|---|
| `NOTICE` | Nada. Queda registrado |
| `WARNING` | Se te avisa una vez. El trabajo continúa |
| `GOVERNANCE` | Se te avisa una vez. El trabajo continúa. Decide antes del próximo freeze |
| `BLOCKING` | La operación afectada se detuvo: una regla que ratificaste dice que esto no debe pasar |

Lo que puedes hacer, cuando quieras:

```bash
bash .gtt/scripts/gtt-observe.sh backlog                              # qué está abierto
bash .gtt/scripts/gtt-observe.sh accept OBS-0003 --by <tú> --apply   # queda así
bash .gtt/scripts/gtt-observe.sh reject OBS-0003 --by <tú> --apply   # la validación falla hasta que desaparezca
bash .gtt/scripts/gtt-observe.sh defer  OBS-0003 --by <tú> --apply   # más adelante
```

Aceptar una observación no cambia el diseño. Si el diseño mismo tiene que
cambiar — el bus de eventos ahora sí es parte de la arquitectura — eso es una
una entrada de la bandeja, un ADR y después un **nuevo freeze**:
`bash .gtt/scripts/gtt-freeze.sh` registra una nueva línea base y conserva la
anterior como historial. No existe el unfreeze.

Lo que GTT vigila es lo que declaraste en la sección 7 de
`gtt-domain/context/stack.md` (`gtt-boundaries`). Mantenlo corto, y reserva
`BLOCKING` para lo que nunca debe pasar sin una decisión.

El primer control que comparten todos los agentes y todas las personas es el
hook de pre-commit de Git: `bash .gtt/scripts/gtt-git-hook.sh install --apply`.
Se puede saltar con `git commit --no-verify`, así que la capa garantizada es
el CI: ejecuta `gtt-validate.sh` y `gtt-check-stack.sh` sobre el pull request.

---

## Actualizar un proyecto: un solo comando

`gtt update` actualiza toda la suite. Si existe un `gtt` más nuevo, se reemplaza primero (verificado, el binario anterior queda como
`gtt.old`) y sigue con el Bootstrap que esa versión trae; después actualiza el Bootstrap de este proyecto, de forma transaccional.
El CLI y el Bootstrap quedan en la misma versión.

También recupera un proyecto clonado, movido de máquina o compartido: el registro de instalación se reconstruye desde el release
publicado de la versión que el proyecto tiene (sin `--base`), los archivos borrados vuelven y los movidos se siguen. Tus propias
ediciones a archivos del paquete se conservan (la versión del release queda al lado como `.gtt-new`); nunca los reemplaza sin tu confirmación.

Lo que **no** hace es tocar `gtt-domain/`: tu backlog, contexto, ADRs y propuestas son del proyecto, no del paquete. Lo que los
validadores nuevos encuentren en ellos se informa como hallazgos, nunca como motivo para quedarse en la versión vieja, y el update
queda hecho. La mayoría de los updates no le piden nada. Solo cuando un release **declara un cambio en la estructura** que el backlog debe llevar te lo dice
el update, y entonces tu agente solo **evalúa** si tu proyecto lo necesita y **te pregunta antes de cambiar nada**; nunca reescribe por su cuenta.
`gtt update` guarda un zip de `gtt-domain/` fuera del proyecto; si dices que sí, tu agente hace un segundo zip dentro del proyecto
(`gtt-domain-migrate.sh begin`) y reescribe **solo Stories**. El Goal, el Scope y el `Approved` de un Epic, todo lo gobernado y el estado
de cada Story quedan exactamente como estaban: `gtt-domain-migrate.sh verify` lo prueba y `restore` lo deshace. **Guarda también una
copia del zip en otro lugar** (otro disco o la nube): es lo único que sobrevive si pierdes la máquina.

Puedes actualizar con una sesión de agente abierta en el proyecto: `gtt update` registra que es un acto tuyo, así que el centinela de la sesión no toma los scripts y hooks nuevos como del agente. Si una actualización quedó cortada igualmente y deja un hook de protección que no es el que GTT instaló, el siguiente `gtt update` devuelve el hook de la versión y guarda el archivo que estaba en `.gtt/local/replaced/`.

```bash
gtt update              # primero gtt (si hay uno más nuevo), luego el Bootstrap de este proyecto
gtt update --no-cli     # solo el Bootstrap de este proyecto
```

---

## Disco: los agentes nunca te dejan sin espacio

Los agentes que trabajan en paralelo reciben cada uno una copia de trabajo (un worktree de Git) con sus propias dependencias,
y un disco lleno los detiene a todos a la vez. Por eso rige por defecto una regla, igual para todos los ADE: **como máximo
3 copias de trabajo a la vez, copias de trabajo y carpetas de los ADE bajo 15 GB, al menos 10 GB libres.** El agente corre
`bash .gtt/scripts/gtt-disk.sh check` antes de crear una copia o lanzar agentes, borra la copia terminada que ya está integrada
(`gtt-disk.sh prune <ruta> --apply`), instala dependencias con la instalación congelada y sin red de su gestor de paquetes, y
deja volcados, audios, datos de prueba y reportes de pruebas en `/tmp`. Nunca bloquea el trabajo ordinario.

Los números son tuyos. **Se recomienda dejar los de por defecto**: un disco lleno puede corromper el trabajo en curso y
limpiarlo después cuesta más que lo que costaron los límites. Si tu máquina es lo bastante grande para otros números:

```bash
bash .gtt/scripts/gtt-disk.sh status                         # los límites vigentes
bash .gtt/scripts/gtt-disk.sh set --max-copies 5 --apply     # más copias (avisa antes)
bash .gtt/scripts/gtt-disk.sh set --max-gb 40 --min-free-gb 30 --apply
bash .gtt/scripts/gtt-disk.sh set --off --apply              # sin regla: no se recomienda
bash .gtt/scripts/gtt-disk.sh set --default --apply          # de vuelta al valor por defecto
```

Se guarda en `.gtt/local/disk.json` solo en esa máquina (nunca se versiona) y un agente no puede cambiarlo.

---

## Sonar: todo en una página

GTT Sonar es la cara visible de la observación. `gtt sonar` genera una página HTML desde el propio estado del proyecto y la abre;
corrido en una carpeta que contiene tus proyectos (`cd ~/dev && gtt sonar`) encuentra todos los proyectos GTT de abajo y los muestra juntos, para moverte entre ellos en la página; no hay nada que listar ni registrar. Un proyecto con un Bootstrap más antiguo se lee con el más nuevo, sin tocarlo. Funciona como el tablero de salidas de un aeropuerto:
ves qué sale, qué se atrasó y qué te espera, pero desde la pantalla no se despega nada.

- **Varios proyectos a la vez:** corre `gtt sonar` dentro de cada uno. Cada proyecto tiene **su propio Sonar en su propio puerto** (intenta usar siempre el mismo), lee
  solo lo suyo con su propia versión, y la pestaña del navegador dice su nombre. `gtt sonar status` lista los que están levantados; `gtt sonar stop` cierra el del proyecto
  en que estás y `gtt sonar stop --all` los cierra todos.
- **Se levanta solo con `gtt sonar`:** el chat te da un enlace únicamente cuando el Sonar de ese proyecto está levantado, y es la dirección exacta con su puerto. Si no,
  te dice que corras `gtt sonar`. Nunca te ofrece un archivo. La página estática sigue disponible si la pides (`gtt sonar --static`).
- **Tres vistas:** portafolio (todos tus proyectos y *te necesito*: solo lo que frena trabajo, ordenado por las stories abiertas que destraba cada cosa. Son las preguntas abiertas, los Epics con trabajo ya construido o en curso y sin aprobar (un comando en lote cuando son varios) y los sets de promoción listos para aplicar. Los Epics sin movimiento esperan en una lista plegada), proyecto (lo que viene, la línea de flujo por Epic, las Stories por estado, las señales) y lo último (lo que hicieron Claude, tú y GTT, por día).
- **El Backlog:** el Plan tiene las cifras, *te necesito*, lo que el agente hace ahora y qué sigue según tu orden; las épicas y sus historias están en la pestaña **Backlog** (una dirección antigua `view=plan&q=EPIC-n` abre el Backlog en lo mismo). *Ver por* documento (por defecto), orden, frente, release o grupo. Por documento, cada documento de tu proyecto dice su estado (sin registrar, pendiente, en revisión, con épicas, terminado, solo consulta) y ofrece *registrar*, *ocultar*, *solo consulta / para construir*, *pedir a claude* y *leer*; en la página estática están los comandos `gtt docs add|use|hide` para copiar. La elección de *ver por* es tuya y queda en tu navegador.
- **Solo lectura.** La página no lee ni escribe nada: se dibuja desde un snapshot que GTT calculó (`gtt-sonar.sh snapshot`). Cada acto que es tuyo es un comando con un botón *copiar*; lo corres en la terminal.
- **Derivada y desechable.** `.gtt/local/sonar.html` y `sonar.json` van fuera de git; si los borras, `gtt sonar` los devuelve. La página del portafolio vive en `~/.gtt/sonar/index.html`.
- **Casi en vivo.** Se regenera cuando cambia el estado (un hook tras escribir en `gtt-domain/`, el inicio de cada sesión y el final de cada acto tuyo) y la página se recarga cada 5 segundos; un botón la pausa.
- **Segura.** Sin servidor, sin red, sin recursos externos. Todo lo que muestra va escapado y se pinta como texto, y una Content Security Policy solo le deja correr su propio script.
- **Sin la página:** `bash .gtt/scripts/gtt-sonar.sh render` la escribe; `bash .gtt/scripts/gtt-sonar.sh snapshot` imprime el JSON (esquema `sonar.v1`).

### Ideas

Una idea son tus propias palabras en `docs/ideas/IDEA-NNN.md`. Escríbela desde la página (el cuadro *nueva idea* arma el comando) o con `gtt idea add '<texto>'`.
GTT guarda el texto tal cual. Cada entrada tiene una etapa y un rastro de líneas con fecha que dice qué fue de ella: triage, cubierta por un Epic, convertida en propuesta
con un REV, aceptada, ratificada, en trabajo, cerrada. Aparcarla (`gtt inbox park`), reabrirla, rechazarla, fijar la prioridad (`gtt inbox priority REF urgente|normal|baja`)
y descartarla (`gtt idea drop`) es tuyo. Sonar muestra el panel Bandeja; `session.md` le dice al agente cuántas entradas esperan (`Bandeja: n nuevas · n en revisión · n por ratificar`).


### Notas

La pestaña **Notas** es tu cuaderno del desarrollo: lo que quieres dejar escrito antes de que sea una idea que lanzas. Con `gtt sonar` escribes el tema, la nota y,
si quieres, un documento del proyecto o una Epic. Queda **un Markdown por tema** en `gtt-domain/notes/`, y `INDEX.md` se genera al guardar: tema, fecha de la última
nota, *en qué va* (su primera línea) y los documentos que nombras. Puedes editar los archivos con tu editor; el índice se pone al día al guardar la siguiente nota
(o con `bash .gtt/scripts/gtt-notes.sh index --apply`). **Pasar a la Bandeja** convierte una nota en una idea y deja el enlace en la nota.

**El camino de una nota.** Cada nota muestra dónde está: **Nota → Idea → Análisis → Historia → Terminado**, y a quién le toca (*te toca* o *le toca al agente*). Arriba se ve
cuántas hay en cada paso, y la tarjeta de la Bandeja dice de qué nota nació. La nota solo guarda `En la Bandeja: IDEA-n`; el resto GTT lo sigue y no lo escribe: la
idea, la propuesta que la cita, las Epics e historias con `Origin:` y su estado. *Terminado* significa que sus historias están en `Done`. Si el camino se detiene
(en pausa, descartada, ya cubierta, bloqueada), lo dice en ese paso. `INDEX.md` no lleva el estado: quedaría atrasado.

Una nota **no** es diseño, backlog ni una decisión: no se trata, no se avisa al agente, no se indexa, no se valida ni se congela, y el agente no la lee salvo que se lo
pidas. Esto último es una instrucción para el agente, no un bloqueo. Las notas quedan en el repositorio: quien lo vea, las ve. La página de solo lectura las muestra;
para escribir hace falta la editable (`gtt sonar`).

### Hablar con el agente en Sonar

Cuando el Bootstrap de tu proyecto y tu `gtt` lo ofrecen, la página tiene un prompt abajo en todas las vistas. Le escribes al agente de tu propio ADE (por ahora Claude Code) y ves en vivo lo que dice y hace: las herramientas que usa, los archivos que toca y, cuando nombra una pregunta, una historia o una Épica, una tarjeta con su estado real, donde respondes. Si necesita un permiso, lo pide en la página. «Detener» corta el turno; las conversaciones se listan y se retoman; una línea te dice qué hiciste desde tu último mensaje, con un botón para avisarle ya. Es el mismo agente de tu terminal, con tu cuenta y tu plan: carga tu `CLAUDE.md`, tu configuración y los hooks de GTT, y no se lanza si esos hooks no correrían. Nunca recibe la cookie de tu página, tu llave ni tu clave. Dos agentes en el mismo repositorio se pisan: Sonar avisa cuando ve a otro trabajando. La terminal y el prompt de tu ADE quedan como están.

**Ratificar en la página.** Aprobar una Épica, promover un set, ejecutar un plan y adoptar un ADR son tuyos, y en la página se hacen solo después de ver lo que aplican: el botón abre el ensayo completo (el mismo texto de la terminal); escribes la referencia (`EPIC-004`, `RUN-007`...) y, donde ejecutaste `gtt-human.sh setup`, tu clave. Lo que confirmas lleva la huella del texto que viste: si lo que haría el acto cambió entre tanto, no se aplica nada y la página te pide mirarlo de nuevo. Un clic nunca basta, y el agente no tiene puerta a nada de esto. Congelar y deshacer siguen en la terminal.

### Pensar las preguntas en Claude web

Una pregunta de negocio necesita más pensamiento del que un agente de código debe gastar de su contexto. La **barra de arriba** de Sonar (en todas las vistas) es la puerta a
**una conversación por proyecto en Claude web**, donde Claude tiene el contexto del proyecto y piensas la pregunta con él:

1. La primera vez, **Crear el hilo** copia el mensaje inicial (resúmenes de tu diseño, cada uno con su ancla, dentro del tamaño que cabe en un enlace; la opción
   *o en Claude Desktop* lo abre prellenado) y abre Claude. Pegas, Claude responde «listo». Copia la URL de esa conversación y regístrala:
   `bash .gtt/scripts/gtt-consult.sh set <URL>`. Desde entonces la barra muestra **Abrir el hilo**.
2. Cada pregunta abierta y la tarjeta de cada propuesta tienen **Consultar en Claude**; la barra tiene **Consultar las abiertas**. Copian la pregunta (sus opciones, la propuesta
   detrás de una revisión y lo que cambió en tu diseño desde tu última respuesta) y abren el hilo. Tú pegas.
3. Cuando decides, el hilo termina con un bloque `Respuesta para GTT:` (una línea `13: 1` por pregunta). Pégalo en el prompt de tu agente: registra cada respuesta con tus palabras
   (`gtt-consult.sh answers`) y Sonar muestra la pregunta como respondida.

El hilo es un espacio de trabajo y GTT es la memoria: tus decisiones, los ADR y las respuestas registradas son la autoridad. Cuando el hilo se llena, **Mensaje inicial** empieza otro desde esos registros.
GTT no envía nada: tú haces clic y pegas. Desde la página servida (`gtt sonar`) haces todo menos ratificar, sin la terminal: **registrar el hilo** en la barra de arriba, **responder** una pregunta con una opción o **con tus palabras**, **traer la respuesta del hilo** (pega el bloque `Respuesta para GTT:` de Claude: Sonar muestra qué entendió y lo registra con un clic), escribir un aporte o una idea. Cada pregunta es una **tarjeta de decisión**, siempre con la misma forma: **en simple** de qué se trata (escrito para alguien que no estuvo en la sesión), un glosario breve de cada código o nombre (`b2 = Backblaze B2, almacenamiento de archivos en la nube`), **qué te toca** (cómo responder y qué pasa si no lo haces), por qué importa, qué hará el agente con cada opción, cuál se recomienda y qué pasa si no respondes. Aprobar una Épica, promover, deshacer y congelar siguen en tu terminal. Las alertas separan **WARNING** (atender pronto) de **NOTICE** (informativo): dos cifras, dos insignias en la pestaña Salud, y en Salud los NOTICE van después de un separador. Tras cada acto una barra dice **esperando al agente**: el agente lo toma en tu próximo mensaje a Claude Code (GTT se lo dice solo); la barra ofrece una línea para pegar si quieres que lo tome ya.

Registras el hilo **una sola vez**: la URL se guarda solo en tu máquina, en `.gtt/local/consult.json` y en tu propio registro (`~/.gtt/threads.json`), así que un clon nuevo, un worktree o un `.gtt/local` limpiado no vuelve a pedirla (un proyecto se reconoce por su primer commit, su remote y su carpeta). Solo `gtt consult clear` la olvida.
Las mismas piezas están en la terminal: `gtt consult` (cómo van las cosas), `gtt consult seed`, `gtt consult batch [REF]`, `gtt consult set <URL>`, `gtt consult clear`, `gtt consult seen`
y `gtt consult answers` (lee el bloque y te da el comando `gtt answer N X` de cada línea: una respuesta es tuya, así que el CLI no registra nada).

---

## Artefactos protegidos (GTTGuard)

Algo de código L3 merece una regla más estricta que "libremente editable":
un archivo, clase o método que un desarrollador marcó explícitamente para
que un agente pueda leerlo y proponer cambios, pero nunca modificarlo por
su cuenta. Eso es GTTGuard — un mecanismo hermano de la gobernanza L0/L1,
no parte de ella.

**Marcar algo como protegido** es una edición de código normal, no un
cambio gobernado: agrega `@GTTGuard` (Java/Python), `[GTTGuard]` (C#), o
`// @GTTGuard` / `# @GTTGuard` (lenguajes basados en comentarios),
opcionalmente con `reason="..."`/`source="..."`, justo arriba de la
declaración — o como primera línea del archivo para proteger todo el
archivo. Usa la skill `gtt-guard` para esto, y después ejecuta:

```bash
bash .gtt/scripts/gtt-guard-sync.sh
```

para regenerar `.gtt/protection/registry.yaml` desde cada marcador en el
código. El registro es derivado, nunca editado a mano —
`gtt-check-protection.sh` hace fallar el build si se desincroniza de lo
que los marcadores realmente declaran.

**Cambiar algo ya protegido** pasa por el formulario 5 de
`gtt-propose-change`, no por una edición directa. Una vez que apruebas la
propuesta **en la conversación**, el agente implementa el cambio
directamente y vuelve a sincronizar el registro — sin ADR, sin script de
promoción. Esto es deliberadamente más liviano que el Límite Humano de
Promoción de arriba: GTTGuard protege código L3 que tú decidiste
proteger, no `gtt-domain/context/` ni `gtt-domain/adr/`, y los dos modelos de promoción
nunca deben confundirse.

En Claude Code, `.claude/hooks/protect-guard.py` bloquea una edición
protegida en tiempo real, resolviendo el tramo de línea actual de cada
símbolo protegido en vivo contra el archivo en disco, de modo que un
método sin proteger junto a uno protegido sigue siendo editable. Kiro,
Codex y GitHub Copilot no tienen un bloqueo equivalente en tiempo real; el
enforcement ahí es `.gtt/scripts/gtt-check-protection.sh` en CI más una
nota en el plano de instrucciones, el mismo respaldo honesto que ya usa la
condición de dos regímenes de `gtt-domain/context/`/`gtt-domain/adr/`.

---

## Ejemplo de solicitud (`gtt change`)

La solicitud debe comunicar intención, no imponer ciegamente una implementación.

```text
¿Qué debe cambiar?
Reemplazar la tecnología actual de caché.

¿Por qué?
La tecnología actual ya no cumple las restricciones operativas acordadas.

Disparador:
Nuevos requisitos de despliegue.

Alcance:
Capa de caché y observabilidad relacionada.

Impacto:
Arquitectura, despliegue, configuración y documentación operativa.

Riesgo:
Compatibilidad de migración e invalidación de caché.

Prioridad:
Alta.
```

El agente debe convertir esto en una propuesta, no editar directamente el mapa arquitectónico.

---

## Capas de contexto

### L0 — contexto gobernado

```text
gtt-domain/context/
```

Contiene la comprensión gobernada actual de la solución.

### L1 — decisiones arquitectónicas

```text
gtt-domain/adr/
```

Contiene decisiones aceptadas y su justificación.

### L2 — documentación

```text
.gtt/docs/
```

Contiene material de referencia humana y documentación metodológica.

### L3 — implementación

```text
src/
tests/
pipelines/
IaC/
```

Contiene la implementación gobernada por las capas superiores.

---

## Freeze y modelo de dos regímenes

GTT distingue:

### Régimen de bootstrap

Antes del freeze:

- el contexto puede ser poblado por el procedimiento de bootstrap;
- el diseño todavía está siendo confirmado;
- el contexto aún no está ratificado.

### Régimen gobernado

Después de:

```text
gtt-domain/.frozen
```

el contexto gobernado queda protegido.

Los cambios arquitectónicos deben seguir el flujo bandeja/propuesta/ADR.

---

## Mantener útil el contexto

Mantén pequeño el contexto que se carga siempre.

`constraints.md` debe contener únicamente restricciones que realmente necesiten estar disponibles continuamente.

Las explicaciones detalladas, metodología, migraciones y material de referencia deben permanecer en `.gtt/docs/`.

No conviertas cada instrucción en una regla permanentemente cargada.

---

## Adaptadores por herramienta

GTT proporciona un adaptador por cada ADE soportado. Un proyecto instala el
adaptador de cada ADE que su humano eligió que participe, con exactamente uno
declarado Primario (un identificador de flujo que no tiene autoridad) — elegido en
el bootstrap y registrado en `.gtt/ade.json`, no copiando archivos después. Varios
ADE pueden trabajar en el proyecto a la vez: los mismos artefactos gobernados y la
misma Frontera de Promoción Humana rigen para todos.

- Claude Code utiliza `.claude/`.
- Kiro utiliza `.kiro/`.
- Codex utiliza `AGENTS.md` y la configuración aplicable, sin archivo adicional.
- GitHub Copilot utiliza `.github/instructions/gtt.instructions.md` más `AGENTS.md`.

Gestiona el conjunto con `.gtt/scripts/gtt-ade.sh` (ensayo hasta `--apply`): `state` muestra
el Primario, los ADE participantes y la salud de cada integración, `validate` falla cuando una
integración participante está rota, `install`/`remove`/`set-primary`/`update` cambian el
conjunto, y `owned` lista exactamente los archivos que GTT instaló para los ADE — lo único que
un clean o un `export --clean` puede eliminar. `gtt-domain/session.md` lleva el mismo estado, de
modo que cualquier ADE que retome el proyecto lo ve.

**Nunca elimines `AGENTS.md`.**

---

## Checklist operativo

Antes de implementar:

- [ ] Leer el contexto gobernado aplicable.
- [ ] Determinar si la tarea es trabajo ordinario o un cambio al diseño gobernado.
- [ ] Trabajo ordinario: hacerlo. Ninguna Story necesita aprobación previa.
- [ ] Un cambio al diseño gobernado, o una Epic nueva/modificada: escribirlo en la bandeja (`gtt idea add`).

Durante la implementación:

- [ ] Mantener la implementación alineada con el contexto.
- [ ] No modificar silenciosamente decisiones gobernadas.
- [ ] Si un archivo/clase/método tiene un marcador `@GTTGuard`, usar `gtt-propose-change` (formulario 5) en lugar de editarlo directamente.
- [ ] Mantener la Story al día sobre la marcha: es el plan de trabajo, así que cuando aparece algo no escrito se actualiza y se continúa; nadie la aprueba.
- [ ] Actualizar el estado de la Story y el Current Focus a medida que avanza el trabajo real.
- [ ] Al terminar, marcar la Story `Done` con `Closed` (fecha, commit o PR, tests que pasaron); marcar la Epic `Completed` cuando todas sus Stories lo estén.
- [ ] Preservar la estructura del proyecto anfitrión.

Antes del merge:

- [ ] Confirmar que existen ADR para los cambios arquitectónicos.
- [ ] Confirmar que el mapa refleja las decisiones aceptadas.
- [ ] Ejecutar el stack check.
- [ ] Revisar el diff resultante.

---

## Principio rector

> **El contexto es la Fuente de Verdad.**

GTT no intenta impedir que la IA modifique software. Establece un límite gobernado alrededor de las decisiones que definen qué debe ser el software.

### Destino del despliegue: repositorio Bootstrap vs. proyecto anfitrión

`readme-gtt.md`, `readme-gtt.es.md` y `AGENTS.md` permanecen en la **raíz
del proyecto** — los puntos de entrada canónicos, leídos antes que
cualquier otra cosa. Todo lo demás sigue el mismo scaffold en el repositorio Bootstrap y en cualquier
proyecto anfitrión donde se instale: el Motor (con la Documentación, incluyendo
este archivo) en `.gtt/`, y el dominio gobernado en `gtt-domain/`.


Cuando un agente despliega GTT dentro de un proyecto anfitrión, DEBE reorganizar el workspace instalado para que coincida con el scaffold de GTT:

```text
/
├── AGENTS.md                     # contrato portable del agente (archivo de descubrimiento del ADE)
├── readme-gtt.md
├── readme-gtt.es.md
├── SOURCE-BRIEF.*                # si existió documento fuente
│
├── .gtt/                         # MOTOR DE GTT-METHOD (maquinaria, estado derivado, documentación propia de GTT)
│   ├── README.md
│   ├── index/
│   ├── protection/
│   ├── ade.json                  #   estado de ADE del proyecto: participantes, primario, registro de instalación (proyectos instalados)
│   ├── scaffold/manifest.yaml    #   también el registro de ADE (overlays:) y las templates: que posee el Bootstrap
│   ├── scaffold/templates/       #   plantillas propiedad del Bootstrap (el Cuestionario Inicial de Diseño)
│   ├── scripts/
│   ├── session-adapters/
│   └── docs/                     #   documentación propia de GTT: index, installation, usage, docs, evidence,
│                                 #   gtt-completion, session-adapter-contract
│
├── gtt-domain/                   # EL DOMINIO GOBERNADO POR GTT-METHOD
│   ├── context/                  #   contexto gobernado L0
│   ├── adr/                      #   decisiones aceptadas L1
│   ├── proposals/                #   borradores gobernados pendientes de decisión humana
│   ├── backlog.md
│   ├── session.md                #   estado operativo derivado (nunca autoridad)
│   ├── state.md                  #   estado derivado en una página; versionado, léelo primero
│   └── .frozen                   #   marcador de freeze, escrito por gtt-freeze.sh
│
└── .claude/ | .kiro/ | .github/instructions/ # OVERLAYS DE ADE - uno por ADE participante; exactamente un ADE es Primario
```

El adaptador de cada ADE participante — `.claude/`, `.kiro/`, o `.github/instructions/gtt.instructions.md` — permanece en la raíz del proyecto anfitrión. Solo se instalan los adaptadores de los ADE participantes.

El agente debe preservar los archivos existentes del proyecto, no sobrescribir conflictos silenciosamente y no ejecutar automáticamente el freeze. La revisión y confirmación humana deben ocurrir antes del freeze.
