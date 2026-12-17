# Guía de GTT

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

> **Cuando el contexto no gobierna a la IA, la IA gobierna la solución.**

Kit de inicio oficial de **Governance Through Thinking (GTT)** — un flujo práctico para el desarrollo de software asistido por IA.

**El contexto es la Fuente de Verdad.**

Compatible con Claude Code, Kiro, GitHub Copilot, Cursor, OpenHands, Google Antigravity y Codex · Apache-2.0

🌐 **Idiomas**
- 🇺🇸 [English (canónico)](guide.md)
- 🇪🇸 Español (actual)

---

## Navegación rápida

  - [Navegación rápida](#navegación-rápida)
  - [Flujo de uso](#flujo-de-uso)
    - [1. Inicializar el contexto gobernado](#1-inicializar-el-contexto-gobernado)
    - [2. Instalación manual](#2-instalación-manual)
    - [3. Instalación asistida por agente](#3-instalación-asistida-por-agente)
  - [Adaptadores de ADE](#adaptadores-de-ade)
  - [Evaluar y potenciar un diseño existente](#evaluar-y-potenciar-un-diseño-existente)
  - [Empezar sin documento de diseño](#empezar-sin-documento-de-diseño)
  - [Scaffolding obligatorio del workspace GTT](#scaffolding-obligatorio-del-workspace-gtt)
    - [Reglas del scaffolding](#reglas-del-scaffolding)
  - [Higiene del workspace](#higiene-del-workspace)
  - [El problema](#el-problema)
  - [Los dos archivos que siempre tocarás](#los-dos-archivos-que-siempre-tocarás)
  - [El mapa](#el-mapa)
  - [Cambiar algo](#cambiar-algo)
  - [Límite Humano de Promoción](#límite-humano-de-promoción)
  - [Backlog](#backlog)
  - [Gobierno y observación: los dos planos](#gobierno-y-observación-los-dos-planos)
  - [Dónde vive cada cosa: fuentes, diseño, backlog](#dónde-vive-cada-cosa-fuentes-diseño-backlog)
  - [Continuidad, revisión y Git](#continuidad-revisión-y-git)
  - [Artefactos protegidos (GTTGuard)](#artefactos-protegidos-gttguard)
  - [Mantener el mapa honesto](#mantener-el-mapa-honesto)
  - [Principio de diseño](#principio-de-diseño)
  - [Estructura](#estructura)
    - [Por qué algunos archivos permanecen en la raíz](#por-qué-algunos-archivos-permanecen-en-la-raíz)
  - [Capas de contexto](#capas-de-contexto)
  - [Primeros pasos](#primeros-pasos)
    - [Actualización al modelo de dos regímenes](#actualización-al-modelo-de-dos-regímenes)
  - [Compatibilidad con herramientas](#compatibilidad-con-herramientas)
    - [Cambiar de ADE más adelante](#cambiar-de-ade-más-adelante)
  - [Lo que mantienes](#lo-que-mantienes)
  - [Requisitos](#requisitos)
  - [Evolución](#evolución)
  - [Licencia](#licencia)

---

## Flujo de uso

### 1. Inicializar el contexto gobernado

**Paso 1 — Comienza con tu diseño, si ya tienes uno.**

Deja tu documento de diseño en la raíz del proyecto. Puede tener cualquier nombre y cualquier formato habitual: `.md`, `.txt`, Word, PDF o equivalente.

No existe una convención de nombre obligatoria. El documento debería estar terminado y no ser un borrador. Cuando corresponda, debe describir:

- idea y objetivo
- visión
- requisitos
- arquitectura propuesta
- stack tecnológico
- restricciones
- reglas de desarrollo

Idealmente, revisa el diseño con un LLM antes de inicializar GTT para detectar inconsistencias.

Si todavía no tienes un documento de diseño, omite este paso. El agente puede definir el contexto contigo mediante conversación.

**Paso 2 — Indica a tu ADE/agente de programación con IA que inicialice GTT.**

Por ejemplo:

> `clone GTT Bootstrap and bootstrap the project`

El agente puede ser Claude Code, Kiro, Codex, Cursor, Copilot, OpenHands, Google Antigravity u otro ADE capaz de seguir el procedimiento de bootstrap de GTT.

El proceso:

1. Descarga/clona GTT Bootstrap en el proyecto — la distribución fuente es un catálogo de todos los adaptadores, no algo que se instale completo.
2. Detecta los ADE candidatos (una observación, nunca una elección), te los muestra y pregunta cuáles participan en el proyecto y cuál es el Primario. Si no puede establecerlo, pregunta en lugar de adivinar — ver [Adaptadores de ADE](#adaptadores-de-ade).
3. Instala el núcleo portable de GTT más únicamente los overlays de los ADE participantes, excluyendo explícitamente los demás.
4. Comprueba si `gtt-domain/context/` todavía contiene placeholders de plantilla.
5. Busca en la raíz el documento de diseño/origen.
6. Si existe más de un candidato, pregunta en lugar de adivinar — y cuando varios son realmente fuentes de diseño, te pregunta si consolidarlos en un único documento o mantenerlos todos como fuentes declaradas. Si no tienes ningún documento de diseño, ofrece el Cuestionario Inicial de Diseño — ver la sección *Empezar sin documento de diseño*.
7. Si existe un documento, lo lee y escribe una **Evaluación del Diseño**: qué tan bueno es, área por área, si cumple el piso mínimo (stack y base de datos decididos) y qué lo potenciaría — ver la sección *Evaluar y potenciar un diseño existente*.
8. Solicita confirmar que el diseño está terminado y no es un borrador. Si es un borrador, o la evaluación lo encontró pobre, ofrece potenciarlo contigo en vez de mapearlo tal como está.
9. Lee el documento confirmado y lo mapea a los seis archivos de contexto gobernado.
10. Pregunta directamente aquello que el documento todavía no responde.
11. Resume el contexto resultante y solicita una segunda confirmación explícita: que los seis archivos realmente representan el diseño.
12. Solo después de esa confirmación escribe los archivos de contexto completos.
13. Conserva el documento fuente como `SOURCE-BRIEF.*` en la raíz cuando se haya proporcionado.
14. Indica que debe revisarse el resultado y ejecutarse `.gtt/scripts/gtt-freeze.sh` para ratificarlo.

Antes del freeze todavía no existe nada ratificado que proteger. Por eso el agente puede escribir `gtt-domain/context/` durante este bootstrap inicial.

El freeze es una **acción humana**. Valida que el contexto ya no contenga placeholders y crea el marcador `gtt-domain/.frozen`, que cambia el proyecto al régimen gobernado y protege las rutas gobernadas contra escrituras directas del agente.

Consulta `.claude/skills/gtt-bootstrap/SKILL.md` para el procedimiento detallado.

A partir de ese momento, el agente lee primero el contexto gobernado antes de tomar decisiones de implementación.

La idea es simple:

> Tú y el agente definen qué quieren construir y cómo debe construirse; tú lo confirmas; GTT convierte ese diseño acordado en contexto gobernado; después la IA desarrolla bajo ese contexto.

**Perfil de Autonomía.** Durante el bootstrap se te pregunta cuánto trabajo operativo quieres delegar en GTT — una sola elección entre **Light**, **Medium**, **Hard** y **Team**. Es un perfil de operación, no un nivel de calidad; GTT deriva de él las políticas técnicas y nunca elige uno por ti. Ningún plan apaga el gobierno. Qué hace cada plan sin preguntar, qué te pregunta y qué exige está detallado en [.gtt/docs/method-plans.es.md](method-plans.es.md).

**Método de desarrollo (Method Governance).** También se te pregunta cómo quieres desarrollar la solución — **Vertical Slice** (recomendado), **DDD**, **Hexagonal**, **Layered**, **Event-First**, que se pueden combinar donde sus packs lo permiten — y cómo quieres empezar — **Walking Skeleton** (recomendado) o directo a la funcionalidad principal. "No estoy seguro, ayúdame a elegir" no decide nada: el agente te propone un método con su razón y tú confirmas; sin tu confirmación queda `OPEN`, y nunca se aplica nada por defecto. El método guía cómo THINK corta tus Epics y escribe sus diseños, el freeze lo ratifica como **Method Lock** en `architecture.md` (con el ADR que lo fija y sus reglas de dependencia en `stack.md`), y `gtt-method.sh check` lo verifica — en el freeze, en `gtt-validate.sh` y en el código mediante un adaptador del lenguaje donde exista (si no, el método se reporta `declared-only`). Después del freeze solo cambia por change request. Los métodos y sus formatos: [.gtt/methods/README.md](../methods/README.md).

**Ejecución simple.** Cuando tienes que ejecutar algo, GTT te da **una línea que dice qué hace y un solo comando**, nunca una secuencia que armar: `gtt run 3`. Detrás hay un script en `gtt-domain/run/` que el agente no escribe: el agente escribe un *plan* breve y GTT genera el script desde una plantilla fija, lo revisa (sin escribir en el contexto gobernado, sin commits salvo que `workflow.md` los permita, sin borrados peligrosos, sin descargas enviadas a un shell), lo sella para que una edición a mano sea rechazada y lo ejecuta solo cuando tú lo dices. `gtt run` lista lo pendiente; `gtt run 3` muestra los pasos, pide confirmar una vez si cambia algo, lo ejecuta, lo registra en `gtt-domain/run/log.jsonl` y lo archiva en `gtt-domain/run/done/` (se guardan los últimos 20). Los actos gobernados conservan su comando y su confirmación (`gtt promote <set>`, `gtt freeze`).

**Lo que te espera.** Todo lo que te necesita es **un archivo pequeño** en `gtt-domain/pending/`, y la carpeta está vacía cuando nada te necesita. El agente resuelve solo lo que puede; te pregunta únicamente lo que es tuyo (una cuenta, una clave, dinero, un tema legal o de producto, un archivo gobernado) y te cuenta una decisión solo si cambia el alcance, el plazo, el costo, la seguridad o el diseño. Ves `@gtt · Te necesito (2)` con cada pregunta y la opción recomendada, y respondes en el chat («14: 1»), en el archivo o con `gtt answer 14 1` (`gtt answer ok` aprueba todas las decisiones). Sin respuesta, el trabajo sigue con la opción recomendada; una decisión que nadie objeta queda firme a los 7 días. El agente aplica tu respuesta, la marca y la sesión siguiente borra el archivo. `gtt pending` lista lo abierto.

**Cambios durante el desarrollo.** Un cambio gobernado puede empezar desde el CLI: el Bandeja: escribes `gtt idea add "<texto>"`, `gtt change ...` (atajo de `gtt idea add --type solicitud`, con campos) o, como arquitecto, `gtt adr new "<título>"`; tu ADE lo triagea en el siguiente punto de corte y lo que necesita decisión llega como propuesta con un `REV` que respondes (`gtt answer 15 1`); `gtt inbox` muestra todo por etapa, `gtt promote`, `gtt approve` o `gtt run N` ratifican y `gtt undo` deshace la última promoción (una congelada se vuelve a congelar sobre el estado anterior — sigue sin existir el unfreeze). Sin el CLI: `bash .gtt/scripts/gtt-change.sh`.

Para los procedimientos detallados, consulta [.gtt/docs/installation.es.md](installation.es.md) y [.gtt/docs/usage.es.md](usage.es.md).

### 2. Instalación manual

GTT también puede instalarse manualmente.

El proyecto debe recibir, como mínimo, el scaffolding definido a continuación. Copia los archivos/directorios distribuidos por GTT al proyecto, conserva las ubicaciones requeridas y completa el contexto gobernado antes de congelarlo.

Consulta [.gtt/docs/installation.es.md](installation.es.md#instalación-manual).

### 3. Instalación asistida por agente

Un ADE puede instalar GTT cuando el usuario le proporciona la URL del repositorio o le solicita inicializar GTT.

El agente debe:

1. Leer primero este README.
2. Identificar el contrato de bootstrap y la estructura obligatoria.
3. Inspeccionar el proyecto anfitrión antes de modificarlo.
4. Detectar documentos de diseño sin adivinar.
5. Informar conflictos en lugar de sobrescribir.
6. Crear el scaffolding requerido.
7. Poblar el contexto mediante el flujo de bootstrap.
8. Obtener confirmación explícita antes de ratificarlo.
9. Ejecutar el freeze cuando corresponda.
10. Informar exactamente qué creó, preservó, omitió o requiere acción humana.

Consulta [AGENTS.md](../../AGENTS.md) para el contrato orientado a agentes.

---

## Adaptadores de ADE

GTT distribuye un núcleo portable más un adaptador por cada ADE soportado.
Un proyecto destino recibe el núcleo portable más el adaptador de cada ADE
que elegiste que participe — nunca el catálogo completo, nunca un adaptador que
nadie eligió. La distribución fuente de GTT Bootstrap contiene todos los
adaptadores porque es un catálogo; instalarlos todos en un proyecto no es el
flujo previsto.

**Un solo modelo de gobernanza, varias superficies de integración, un ADE Primario.**
Un proyecto puede usar un ADE o varios, incluso a la vez (tres terminales en un
mismo editor, por ejemplo). La gobernanza, los artefactos gobernados y la
Frontera de Promoción Humana son los mismos para todos, y cada ADE participante
recibe su overlay — la gobernanza nunca depende de que el Primario sea el activo.
Exactamente un ADE participante es el **ADE Primario**: el entorno principal del
flujo de trabajo del proyecto. Es un identificador de flujo, no una autoridad: no
supera, aprueba ni arbitra a ningún otro ADE, y ningún ADE ratifica nada.

| Término | Significado |
| --- | --- |
| Detectado | Observado en esta máquina o en el repositorio. Solo un candidato — nunca instalado, autorizado, gobernado ni participante por sí mismo. |
| Participante | Elegido por ti para que GTT lo gobierne; recibe su overlay. |
| Primario | Un ADE participante, elegido por ti. |

La elección queda registrada en `.gtt/ade.json` y el registro de ADE es la sección
`overlays:` de `.gtt/scaffold/manifest.yaml`; ambos se leen y escriben solo a través
de `.gtt/scripts/gtt-ade.sh` (`list`, `detect`, `state`, `validate`, `owned`, `install`,
`adopt`, `set-primary`, `record`, `remove`, `update`). Todo comando que escribe es un
ensayo hasta `--apply`, nunca sobrescribe un archivo que GTT no instaló y revierte si
algo falla. Los archivos de instrucciones y los overlays (`AGENTS.md`, `.claude/`,
`.kiro/`, `.github/instructions/`, `.codex/`, la memoria o el historial de sesiones de un ADE) son
superficies de integración: permiten que un ADE participe en GTT y nunca se convierten
en una autoridad propia.

**Núcleo portable:** `AGENTS.md`, `readme-gtt.md`, `readme-gtt.es.md`, `SOURCE-BRIEF.*` (si existió documento fuente) en la raíz del proyecto, más el dominio gobernado (`gtt-domain/`: `context/`, `adr/`, `proposals/`, `backlog.md`, `session.md`) y el Motor de GTT (`.gtt/`, incluida la documentación propia de GTT en `.gtt/docs/`, declarado por `.gtt/scaffold/manifest.yaml`).

Qué contiene el adaptador de cada ADE — un proyecto con varios ADE participantes tiene la unión de sus filas:

| ADE anfitrión | Adaptador | `.claude/` | `.kiro/` | `AGENTS.md` | `.github/instructions/gtt.instructions.md` |
| --- | --- | :---: | :---: | :---: | :---: |
| Claude Code | Claude | SÍ | NO | SÍ | NO |
| Kiro | Kiro | NO | SÍ | SÍ | NO |
| Codex | Portable/AGENTS | NO | NO | SÍ | NO |
| GitHub Copilot | Copilot | NO | NO | SÍ | SÍ |
| Cursor | Cursor | NO | NO | SÍ | NO |
| OpenHands | OpenHands | NO | NO | SÍ | NO |
| Google Antigravity | Antigravity | NO | NO | SÍ | NO |
| Otro ADE soportado | Solo el adaptador explícito | solo si está mapeado | solo si está mapeado | según soporte | según soporte |
| ADE desconocido | Portable/desconocido | NO | NO | no adivinar | NO |

Cursor, OpenHands y Antigravity se integran mediante archivos propios, fuera de
las cuatro columnas de arriba, y GTT es dueño solo de esos archivos — nunca del
`.cursor/`, `.agents/` o `.openhands/` del proyecto. `.agents/` es compartido:
lo leen OpenHands y Antigravity, y pueden usarlo las herramientas del propio
proyecto:

| ADE | Qué instala GTT | Cómo lo carga el ADE |
| --- | --- | --- |
| Cursor | `.cursor/rules/gtt.mdc` (siempre aplicada), `.cursor/rules/gtt-implementation.mdc` (adjunta a `src/`, `lib/`, `tests/`) y `.cursor/hooks.json` | Cursor lee las reglas de proyecto en `.cursor/rules/*.mdc`, `AGENTS.md` de forma nativa, y los hooks de proyecto en `.cursor/hooks.json` |
| OpenHands | `.agents/skills/gtt/SKILL.md` y `.openhands/hooks.json` | OpenHands incluye `AGENTS.md` en cada conversación, carga los skills del repositorio desde `.agents/skills/`, y los hooks desde `.openhands/hooks.json` |
| Google Antigravity | `.agents/rules/gtt.md` (siempre activa), `.agents/rules/gtt-implementation.md` (adjunta a `src/`, `lib/`, `tests/`), `.agents/workflows/gtt.md` (`/gtt`) y `.agents/hooks.json` | Antigravity lee `AGENTS.md`, las reglas de workspace en `.agents/rules/*.md`, y los hooks desde `.agents/hooks.json` |

Los tres archivos de hooks apuntan a un único motor compartido,
`.gtt/scripts/gtt_protect.py`, que aplica las mismas reglas que los hooks de
Claude Code — rutas gobernadas, régimen de freeze, scripts de promoción,
GTTGuard — y responde en el formato de cada ADE; al iniciar sesión inyecta el
contexto de sesión donde el ADE tiene ese evento. El motor está probado contra
los mensajes que cada ADE documenta, pero **no fue verificado dentro de Cursor,
de OpenHands ni de Antigravity**. El registro lo dice (`enforcement:
realtime-hook-unverified`), y hasta que alguien lo compruebe en el ADE la
compuerta de CI es la única capa garantizada ahí. Si el proyecto ya tiene su
propio `hooks.json`, `gtt-ade.sh install` informa el conflicto y no escribe
nada — hay que combinar las entradas de GTT a mano.

Qué significa "soportado" para Antigravity: GTT instala, registra, valida y
mantiene la integración. No significa que Antigravity garantice el bloqueo en
tiempo real.

| Antigravity | Estado |
| --- | --- |
| Registro, detección, instalar / actualizar / quitar, participante, Primario, el contrato mediante `AGENTS.md` más la regla, validación, compuerta de CI | soportado |
| Contexto de sesión y procedimientos de GTT | parcial — Antigravity no tiene evento de inicio de sesión, así que la regla le indica al agente ejecutar `gtt-session-context.sh`; ambos dependen de que el modelo siga la instrucción |
| El bloqueo en tiempo real en su CLI, su IDE y su app de escritorio; si `AGENTS.md` se carga entero (es más grande que el límite por archivo que Antigravity documenta para las reglas); qué hace Antigravity con el código de salida del hook | **sin verificar** |
| Contexto inyectado al iniciar sesión, fusión con un `.agents/hooks.json` existente, skills nativas de Antigravity | no soportado |

Kiro y GitHub Copilot reciben el mismo motor mediante sus propios archivos de hooks:

| ADE | Qué instala GTT | Cómo lo carga el ADE |
| --- | --- | --- |
| Kiro | `.kiro/steering/*.md`, `.kiro/hooks/gtt-protect.json` (el bloqueo de escritura) y `.kiro/hooks/detect-drift.json` (observación después de una escritura), ambos en el esquema v1 de hooks de Kiro | Kiro lee steering y hooks desde `.kiro/`. **No** lee reglas de permisos desde un repositorio: viven por usuario, fuera de él. `.gtt/scaffold/ade/kiro-permissions.yaml` es una plantilla que instalas tú |
| GitHub Copilot | `.github/instructions/gtt.instructions.md` (`applyTo: "**"`) y `.github/hooks/gtt-protect.json` | Copilot lee `AGENTS.md`, `.github/copilot-instructions.md` y `.github/instructions/**/*.instructions.md`; los hooks de `.github/hooks/*.json` corren solo en el cloud agent y en el CLI. GTT es dueño únicamente de esos dos archivos, nunca del resto de tu `.github/` |

Ambos hooks se construyeron a partir de la documentación de cada proveedor y
**ninguno se ha verificado dentro del ADE** (`enforcement: realtime-hook-unverified`).
Hay dos cosas que su documentación no fija, y por eso GTT no las afirma: los
nombres de las herramientas de Kiro y de los campos del evento que envía, y los
campos dentro del `toolArgs` de Copilot. El motor lee los nombres que usan los
demás ADEs y deja pasar lo que no reconoce. El hook pre-tool de Copilot falla
cerrado - un hook que se cae deniega la llamada -, así que el de GTT nunca sale
con un código distinto de 0 ahí: un motor roto permite la llamada y avisa por
stderr de que no se comprobó.

La detección se basa en el entorno realmente presente, nunca en el modelo
subyacente. Un modelo Claude no es Claude Code; un modelo GPT no es Codex; la API
de Anthropic u OpenAI por sí sola tampoco lo es. Y detectar no es participar:
archivos o un binario encontrados para un ADE (`gtt-ade.sh detect`) lo convierten en
un *candidato*. Si el proyecto destino ya muestra archivos de más de un ADE (por
ejemplo, una configuración parcial previa dejó tanto `.claude/` como `.kiro/`), el
agente no adopta uno solo porque sus archivos existan — te muestra los candidatos y
pregunta:

> Se detectaron estos ADE posibles.
>
> - Claude Code
> - Kiro
>
> ¿Cuáles de ellos deben participar en este proyecto (GTT instala y gobierna la
> integración de cada uno) y cuál es el ADE Primario?

Solo Claude Code tiene un bloqueo de escritura en tiempo real; cualquier otro ADE
participante se gobierna por sus instrucciones más el CI gate
(`gtt-check-protection.sh`) — gobernado no es lo mismo que bloqueado, y a ningún ADE
se le atribuye una garantía que no tiene (`enforcement:` en el registro lo declara
por ADE).

Para un ADE sin adaptador nativo, GTT instala solo el núcleo portable e
informa claramente que no existe un adaptador nativo — nunca inventa uno.

Volver a ejecutar el bootstrap nunca elimina un ADE participante, nunca
reintroduce un ADE que una ejecución previa excluyó salvo que tú lo indiques, y
nunca cambia el ADE Primario salvo que tú lo indiques. Un proyecto anterior a
`.gtt/ade.json` sigue funcionando sin cambios; `gtt-ade.sh adopt` registra su ADE
existente como Primario y participante — solo cuando eso coincide con el estado real
(donde hay varios overlays, nunca se adivina).

Algoritmo completo: `.claude/skills/gtt-bootstrap/references/ade-overlays.md`. Valida un
proyecto instalado con `.gtt/scripts/gtt-check-adapter.sh` (cada ADE participante
contra `.gtt/ade.json`; una integración ausente o inconsistente FALLA, un ADE
detectado que no participa es una ADVERTENCIA). La matriz de un solo ADE anterior
sigue disponible como `.gtt/scripts/gtt-check-adapter.sh <claude|kiro|codex|copilot|unknown>`.

---

## Evaluar y potenciar un diseño existente

Tener un documento de diseño no es lo mismo que tener un diseño suficientemente
bueno para gobernar. Cuando existe uno, la etapa Think empieza con una
**Evaluación del Diseño** (`.gtt/scaffold/templates/gtt-design-assessment.md`,
materializada en `gtt-domain/proposals/bootstrap/design-assessment.md`) que
escribe el ADE Primario y lees tú:

| Parte | Qué dice |
|---|---|
| Por área | Visión, alcance, usuarios, capacidades, requisitos no funcionales, arquitectura, stack tecnológico, datos, seguridad, integraciones, despliegue, arquitectura de desarrollo, observabilidad, restricciones — cada una `SOLID`, `THIN` o `MISSING`, con el lugar del documento que sostiene la calificación |
| Piso mínimo | El problema y el alcance están enunciados, el estilo arquitectónico está enunciado, **el stack tecnológico está decidido** (lenguaje y runtime, framework, modelo de cómputo) y **la base de datos está decidida** o se declara que no hace falta |
| Veredicto | `STRONG`, `ADEQUATE` o `POOR`. Por debajo del piso el diseño es `POOR`, sin importar lo demás |
| Plan de potenciación | Qué lo mejoraría. Para cada capa del stack sin decidir o decidida sin razón: las opciones que encajan en *este* proyecto, los trade-offs de cada una, y una recomendación que dice qué optimiza y qué sacrifica |

**La potenciación se ofrece cuando el diseño es `STRONG` o `ADEQUATE`, y es
obligatoria cuando es `POOR`** — un diseño sin stack decidido no se mapea al
contexto gobernado tal como está. Potenciar se hace por escrito, no en la
conversación: el ADE lleva lo que tus documentos ya establecen al Cuestionario
Inicial de Diseño, cada afirmación con el `[FUENTE]` de donde salió, y te
entrevista solo sobre lo que estaba flojo o faltaba. Tus documentos nunca se
reescriben.

**THINK Depth — cuánto profundiza la evaluación.** Lo eliges tú al empezar la
evaluación; el ADE pregunta una vez y nunca lo infiere:

| | `QUICK` | `STANDARD` | `DEEP` |
|---|---|---|---|
| Para | diseños simples o pequeños | proyectos normales | sistemas complejos, críticos o de alta incertidumbre |
| Evaluación | las áreas del piso y las que tus documentos hacen relevantes; faltantes críticos | todas las áreas, con su evidencia | exhaustiva; arquitectura, requisitos no funcionales, seguridad, datos, integraciones, despliegue, observabilidad, arquitectura de desarrollo y restricciones en profundidad |
| Stack | opciones solo para una capa del piso sin decidir | alternativas razonables, trade-offs, una recomendación | alternativas de stack **y** de arquitectura, con dependencias y riesgos explícitos |
| Cuestionario | reducido: solo lo que el piso o un faltante crítico necesita | adaptativo: lo que estaba flojo o faltaba | profundo e iterativo |

La profundidad decide cuánto escarba THINK, nunca qué reglas puede saltarse.
En todos los niveles el piso se evalúa línea por línea y un diseño por debajo
es `POOR`, las opciones son `[PROPUESTA]`, lo desconocido queda `[VACÍO]`, los
desacuerdos quedan `[CONFLICTO]`, decides tú, y el freeze funciona igual.
**No** es el Perfil de Autonomía: son independientes y se eligen por
separado. Si no eliges ninguno, aplica `STANDARD` como respaldo y se informa
como *no seleccionado*.

El ADE nunca cambia la profundidad. Cuando lo que encuentra justifica un nivel
más profundo — datos regulados, requisitos que condicionan la arquitectura,
documentos que discrepan en algo estructural — **propone** un escalamiento, de
a un nivel y con la evidencia, en el registro de escalamiento de la
evaluación, y sigue trabajando en el nivel actual hasta que lo aceptes o lo
rechaces. `gtt-project.sh think` informa la profundidad registrada, y la
validación falla ante una profundidad que nadie decidió o un veredicto
superior a `POOR` con el piso sin cumplir.

GTT te ayuda a llegar al mejor stack; no lo elige. Cada opción y cada
recomendación es una `[PROPUESTA]`, y solo las que tú decides pasan a formar
parte del diseño.

**Más de un documento de diseño.** Se resuelven antes de seguir con el diseño,
y tú eliges cómo:

| Opción | Qué pasa |
|---|---|
| `CONSOLIDATE` | El ADE redacta un único documento de diseño a partir de todos — cada afirmación con su `[FUENTE]`, cada desacuerdo visible como `[CONFLICTO]` para que tú lo resuelvas. Tras tu revisión es el único documento fuente |
| `KEEP_AS_SOURCES` | Cada documento queda como está, declarado en el manifiesto de fuentes con una autoridad y una precedencia inequívoca. Todos son contexto durante el trabajo de diseño; la precedencia ordena la lectura y nunca borra un conflicto |

La evaluación es una instrucción para el ADE y un documento para ti: no decide
ni gobierna nada, y la calificación es juicio del ADE — nada determinista la
verifica.

---

## Empezar sin documento de diseño

Si el proyecto no tiene un documento de diseño suficiente, el Bootstrap ofrece su
**Cuestionario Inicial de Diseño** (`.gtt/scaffold/templates/gtt-initial-design-questionnaire.md`,
declarado en `templates:` del manifest). Es un instrumento de elicitación para el ADE
Primario, no lógica del CLI ni arquitectura gobernada:

1. Se detecta la necesidad (tú, el ADE o un CLI) y se solicita la plantilla al
   Bootstrap — `.gtt/scripts/gtt-template.sh materialize initial-design-questionnaire --apply`
   crea la copia de trabajo en `gtt-domain/proposals/bootstrap/initial-design-questionnaire.md`.
   Nadie más lleva una copia del cuestionario ni de su metodología.
2. El ADE Primario conduce una entrevista adaptativa: primero inspecciona el proyecto,
   te pregunta solo lo que falta y va completando el documento. No se espera que
   completes tú solo todo el formulario.
   No necesitas saber dónde está ni pedirlo: abre el proyecto en el ADE Primario y
   escribe cualquier cosa — su primera respuesta inicia la entrevista, o la reanuda donde
   quedó en una sesión anterior, sin volver a preguntar lo ya respondido. `/gtt` la inicia
   explícitamente donde el ADE lo admite. `bash .gtt/scripts/gtt-project.sh elicitation`
   muestra en qué estado está: `pending`, `in-progress` o `complete`.
3. Lo desconocido queda como `[VACÍO]` (mejor que una respuesta inventada); los
   desacuerdos como `[CONFLICTO]`; las sugerencias del ADE como `[PROPUESTA]` hasta que
   decidas. Ninguno es una decisión confirmada.
4. La entrevista siempre llega a la arquitectura y al stack: no está lista hasta que el
   problema y el alcance, el estilo de arquitectura, el stack y el almacenamiento estén
   decididos por ti (su *Minimum floor*, el mismo que debe cumplir un documento de diseño).
5. Tras tu revisión (registrada en su sección 24), con Readiness `READY` o `READY_WITH_OPEN_ITEMS`, el cuestionario
   completo es tu documento fuente (Confirmación A): se preserva textualmente como
   `SOURCE-BRIEF.md` y el contexto gobernado se deriva de él mediante el bootstrap
   normal y la Confirmación B. Completar el cuestionario nunca hace que algo quede
   gobernado por sí mismo.

---

## Scaffolding obligatorio del workspace GTT

Al realizar el bootstrap de GTT en un proyecto, **el agente de programación con IA/ADE DEBE crear y preservar exactamente la siguiente estructura**:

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
│   ├── scaffold/manifest.yaml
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
│   └── .frozen                   #   marcador de freeze, escrito por gtt-freeze.sh
│
└── .claude/ | .kiro/ | .github/instructions/ # OVERLAYS DE ADE - uno por ADE participante; exactamente un ADE es Primario
```

### Reglas del scaffolding

- `AGENTS.md`, `readme-gtt.md`, `readme-gtt.es.md` y `SOURCE-BRIEF.*` (cuando existe) DEBEN permanecer en la raíz.
- El dominio gobernado — `gtt-domain/context/`, `gtt-domain/adr/`, `gtt-domain/proposals/`, `gtt-domain/backlog.md`, `gtt-domain/session.md`, `gtt-domain/.frozen` — DEBE generarse directamente bajo `gtt-domain/`, nunca en otro lugar para moverlo después. `gtt-domain/.frozen` solo lo escribe `.gtt/scripts/gtt-freeze.sh`, tras confirmación humana; `gtt-domain/session.md` es derivado y lo regenera `.gtt/scripts/gtt-status.sh`.
- El Motor de GTT (`scaffold/`, `scripts/`, `index/`, `protection/`, `session-adapters/`) y la documentación propia de GTT (`docs/`: `index.md`, `installation.md`, `usage.md`, `method-plans.md` y sus pares `.es.md`, `gtt-completion.md`, `evidence.md`, `docs.md`, `session-adapter-contract.md`) DEBEN vivir bajo `.gtt/`, y el README de GTT Bootstrap DEBE instalarse como `.gtt/README.md`. `.gtt/scaffold/manifest.yaml` es la definición canónica y declarativa de este scaffold.

- El agente NO DEBE mover, renombrar, duplicar ni redistribuir artefactos de GTT fuera de esta estructura.
- El agente DEBE preservar la estructura existente del proyecto anfitrión y NO DEBE sobrescribir silenciosamente un archivo existente con el mismo nombre. Los conflictos DEBEN informarse y resolverse explícitamente.
- Los archivos específicos del ADE — `.claude/`, `.kiro/` o `.github/instructions/gtt.instructions.md` — permanecen en sus ubicaciones requeridas y no modifican el contrato de workspace de GTT. Solo se instalan los adaptadores de los ADE participantes; ver [Adaptadores de ADE](#adaptadores-de-ade).

Esta estructura es un **contrato de bootstrap de GTT**, no solamente una convención documental.

---

## Higiene del workspace

**GTT mantiene separados dos hogares: el Motor (`.gtt/`) y el dominio gobernado
(`gtt-domain/`), más el overlay del ADE.**

La raíz del proyecto pertenece al proyecto. GTT ocupa exactamente dos de sus
directorios, ambos con nombre propio para que no puedan colisionar con los
`docs/`, `context/`, `adr/` o `proposals/` del propio proyecto: `.gtt/` contiene la
maquinaria propia de GTT (scripts, identidad de artefactos e índice técnico,
registro de protección, declaraciones de adaptadores de sesión, el manifest del
scaffold) y la documentación propia de GTT (`.gtt/docs/`); `gtt-domain/` contiene
el dominio gobernado por GTT-Method — `context/`, `adr/`, `proposals/`,
`backlog.md`, `session.md`, `.frozen`. Junto a ellos la raíz
solo conserva los puntos de entrada humanos (`readme-gtt.md`, `readme-gtt.es.md`,
`SOURCE-BRIEF.*`), `AGENTS.md` y el overlay del ADE — instrucciones a agentes, en
ninguno de los dos grupos.

El invariante: la autoridad arquitectónica (L0/L1) existe solo en
`gtt-domain/context/` y `gtt-domain/adr/`; la lógica ejecutable de GTT existe solo
en `.gtt/`. `gtt-domain/` no contiene ninguna en operación: `gtt-domain/proposals/`
contiene borradores gobernados, incluidos los scripts de promoción que solo un
humano ejecuta.

La prueba: *¿puedo saber, solo por el nombre del directorio, si un archivo es
maquinaria o documentación sobre GTT (`.gtt/`), o estado gobernado del proyecto
(`gtt-domain/`)?*

| Parte | Dónde | Pertenece a |
| --- | --- | --- |
| Motor | `.gtt/` (incluido `.gtt/docs/`) | GTT |
| Dominio gobernado | `gtt-domain/`: `context/`, `adr/`, `proposals/`, `backlog.md`, `session.md`, `.frozen` | el Solution Designer (los agentes solo redactan en `gtt-domain/proposals/`) |
| Overlay del ADE | `.claude/`, `.kiro/`, `.github/instructions/` | las integraciones de ADE — una por ADE participante, exactamente una Primaria (un identificador de flujo, nunca una autoridad) |


`.gtt/scaffold/manifest.yaml` declara este scaffold. Hay un único scaffold; los ADE
solo le añaden un overlay. El bootstrap genera cada artefacto directamente donde
corresponde — nunca lo escribe en otro lugar pidiéndote que ordenes después, como
versiones anteriores pedían borrar adaptadores de ADE no usados. Ver *Adaptadores de
ADE* arriba para el mismo principio de generación selectiva aplicado a las
integraciones de herramientas. `.gtt/` y `gtt-domain/` tienen nombre propio y no colisionan con los `docs/`, `context/` o `adr/`
del proyecto anfitrión: si el proyecto anfitrión ya tiene alguno de los dos, el bootstrap se
detiene e informa el conflicto en lugar de combinarlos.

---

## El problema

La IA acelera la implementación. Los humanos gobiernan el contexto y la arquitectura.

El modo de fallo no es necesariamente el código defectuoso: los agentes pueden escribir código razonable de manera individual. El problema más profundo es la **deriva arquitectónica**: una secuencia de cambios individualmente defendibles que, en conjunto, desplaza la solución hacia un lugar que nadie decidió alcanzar.

La deriva suele ser invisible a nivel de commit y solo resulta evidente a nivel de arquitectura, precisamente el nivel que menos se revisa de manera continua.

GTT convierte la arquitectura y su contexto en activos explícitos, protegidos y legibles por máquinas. Cambiar decisiones gobernadas pasa a ser un acto deliberado y no un efecto secundario de la implementación.

---

## Los dos archivos que siempre tocarás

| Archivo | Qué es | Cuándo lo tocas |
| --- | --- | --- |
| **`SOURCE-BRIEF.*`** (raíz del proyecto) | Tu diseño original: visión, arquitectura, stack, restricciones, en tus propias palabras | Una vez, antes o durante la configuración |
| **`docs/ideas/IDEA-NNN.md`** (`gtt idea add`) | La puerta de entrada para solicitar un cambio: tus palabras, nunca reescritas | Cuando deba cambiar una decisión gobernada o la línea de desarrollo |

`SOURCE-BRIEF.*` permanece en la raíz del proyecto — el único artefacto de GTT que es puramente tuyo para encontrar rápido, nunca maquinaria de gobernanza. Tus ideas están en `docs/ideas/` y son el único punto de entrada que usas constantemente (`gtt idea add`).

`gtt-domain/context/stack.md` es el archivo que leerás con mayor frecuencia —el mapa de una pantalla de lo que es el sistema—, pero es un resultado y no un archivo que normalmente debas editar manualmente. Los cambios aprobados llegan mediante el Bandeja.

---

## El mapa

`gtt-domain/context/stack.md` responde **“¿qué es este sistema?”** sin abrir el código.

Proporciona siete vistas:

| # | Vista | Responde |
| ---: | --- | --- |
| 1 | Stack de un vistazo | ¿Sobre qué está construido y qué ADR lo bloqueó? |
| 2 | Mapa de componentes | ¿Qué se comunica con qué y mediante qué protocolo? |
| 3 | Topología de despliegue | ¿Dónde se ejecuta cada pieza? |
| 4 | Observabilidad | Si falla a las 3 a. m., ¿dónde miro? |
| 5 | Reglas de dependencias | ¿Qué módulo puede llamar a cuál? |
| 6 | Historial de cambios del mapa | Una fila por cada ADR aceptado |
| 7 | Límites | ¿Dónde un cambio en el código significa que el diseño pudo haber cambiado, y qué tan serio es? La observación los vigila |

El mapa usa Markdown más Mermaid, por lo que se renderiza en GitHub y en los IDE. No hay una imagen que regenerar ni una herramienta de diagramación que mantener. Además, se puede revisar como código: un pull request muestra exactamente qué cambió en la arquitectura.

Una fila de la tabla de stack sin un ADR en la columna **Locked by** es, por sí misma, un hallazgo: una decisión entró al sistema sin pasar por gobernanza.

---

## Cambiar algo

Existe una única puerta de entrada, el **Bandeja** (Inbox). No necesitas buscar qué archivo gobernado modificar. Haces tres cosas: **escribir**, **decidir** y **ratificar**.

```text
docs/ideas/IDEA-NNN.md  ->  triage + PROP + REV  ->  respondes  ->  paquete  ->  ejecutas un comando  ->  adr/ + context/ (nuevo freeze)
   escribes (gtt idea add)   agente (gtt-inbox.sh)   gtt answer N k   agente      el Límite Humano de Promoción   gobernado
```

Cada entrada tiene una etapa: `new` → `review` → `accepted` → `ratify` → `work` → `closed` (o `parked`, `rejected`); la etapa es la última línea del rastro de la entrada, con fecha y autor, y `gtt inbox` y Sonar la muestran. Escribe `gtt idea add "<texto>"` o `gtt change --change "..." --reason "..."` (una solicitud con campos de disparador, alcance, impacto, riesgo y prioridad); el arquitecto que redacta el ADR a mano usa `gtt adr new "<título>"`, y `gtt adr adopt <archivo>` recoge uno escrito a mano. El agente la clasifica por nivel: `work` (una Story, sin preguntarte), `spec` (un CHANGE del diseño de una Epic), `scope` (una Epic) o `arch` (un ADR). Solo el nivel `work` no te pide nada; el resto espera tu respuesta en un `REV` con la prioridad (urgente, normal, baja). Detalle: `.gtt/docs/agents/operations.md` → *Inbox*.

Para una propuesta, el agente devuelve una propuesta completa con:

- decisión actual
- cambio sugerido
- impacto
- riesgo
- alternativas
- filas exactas del mapa que cambian

Tú aceptas la propuesta (`gtt answer N 1`). El agente entonces prepara un **paquete de promoción** en `gtt-domain/proposals/`: el borrador del ADR, el texto completo de cada archivo afectado bajo `gtt-domain/context/`, y un script ejecutable:

```bash
bash .gtt/scripts/gtt-promote.sh ADR-NNN-<slug>
```

Revisa la propuesta, el ADR y el script, y ejecuta tú mismo ese único comando desde la raíz del proyecto. El script te deja `view` (ver) el texto del ADR y el diff exacto contra el contexto actual, y solo aplica todos los archivos afectados juntos cuando respondes `yes`; nunca lo ejecuta el agente — ver [Límite Humano de Promoción](#límite-humano-de-promoción).

**El agente escribe sus borradores en `gtt-domain/proposals/drafts/` y los registra con `gtt-inbox.sh propose`; desde ahí la propuesta (`PROP-NNN`) es del motor. Tras el freeze, `gtt-stage.sh` se niega a preparar un set que toque contexto o ADR sin `--origin` de una entrada que aceptaste.**

El trabajo rutinario de implementación no necesita entrar en este flujo. Si las tareas normales requieren propuestas repetidamente, probablemente las restricciones están escritas de forma demasiado amplia.

---

## Límite Humano de Promoción

Preparar un cambio gobernado y promoverlo son actos distintos, y GTT los
mantiene así:

```text
PROPUESTA -> PAQUETE DE PROMOCIÓN -> REVISIÓN HUMANA -> EJECUCIÓN HUMANA EXPLÍCITA -> CAMBIO GOBERNADO
```

> **La IA puede preparar el cambio. La IA no puede promover el cambio de forma autónoma.**

El agente puede analizar el impacto, redactar la propuesta, redactar el ADR,
preparar los archivos afectados bajo `gtt-domain/context/`, y generar el script de
promoción. No puede ejecutar ese script, editar `gtt-domain/adr/` o `gtt-domain/context/`
directamente, ni tratar una propuesta, un ADR o un script redactados como una
aprobación — cada promoción gobernada necesita su propia decisión humana
explícita, y aprobar un cambio nunca se traslada al siguiente.

El script de promoción es en sí mismo un artefacto GTT, no un envoltorio de
conveniencia. Vive en `gtt-domain/proposals/`, nombra en su cabecera la propuesta y
el ADR a los que pertenece, pide una confirmación final antes de escribir
nada, aplica todos los archivos que el cambio toca en una sola ejecución, y
falla con claridad en lugar de dejar el mapa a medio actualizar. Regla
completa: `AGENTS.md` → *Human Promotion Boundary*.

---

## Backlog

`gtt-domain/backlog.md` es la línea de desarrollo: Epics, Stories, y el trabajo
que actualmente se espera construir. Responde "qué existe, qué sigue, qué
está bloqueado" — es un artefacto de planificación, no arquitectura, y
nunca una segunda fuente de verdad junto a `gtt-domain/context/`.

```text
Contexto Gobernado / L0  ->  ADR  ->  gtt-domain/backlog.md  ->  Implementación
```

Una Story nunca sobrescribe silenciosamente la arquitectura; lo que hace el ADE cuando una la contradice está dicho una sola vez, en `AGENTS.md` → *Backlog* (*Precedence*).

**Dos clases de entrada, gobernadas de forma distinta:**

| Entrada | Qué es | Quién decide |
| --- | --- | --- |
| **Epic** | Intención y alcance: su objetivo, qué incluye, dónde termina | La persona la aprueba (`**Approved:** quién — AAAA-MM-DD`). Agregar, eliminar o cambiar materialmente una es decisión humana |
| **Story** | El plan de trabajo dentro de una Epic aprobada | El ADE. Crea, divide, reescribe, implementa y cierra Stories por su cuenta — nadie aprueba una Story |

**Una Story no es una compuerta.** Una versión anterior exigía diseñar y
aprobar cada Story antes de implementarla. Eso metía a la persona dentro del
ciclo del trabajo ordinario. Una Story es un plan de cómo llegar, no una
decisión sobre qué es el sistema: lo que protege el diseño no es una firma en
una Story sino la **observación** (sección siguiente). Si el trabajo detrás de
una Story introduce una tecnología troncal nueva o cambia un contrato, GTT lo
informa, diga lo que diga la Story.

El trabajo que la persona pide directamente no necesita una Epic primero. Si
hay Epics definidas en otro lado que faltan en el backlog, el agente informa
la brecha — no las ignora y no inventa requisitos de negocio.

**El cierre es evidencia.** Una Story en `Done` registra `Closed`: la fecha y
con qué se cerró — commit o PR, tests que pasaron. Una Epic está `Completed`
solo cuando todas sus Stories están `Done` o `Cancelled`.

**El orden de las Epics es tuyo.** Lo que el agente toma después se decide en un solo lugar: lo que está en curso, una Epic `urgent`, luego
tu lista (`gtt-domain/order.md`, que fijas en Sonar o con `gtt order`; el agente la lee y nunca la escribe), luego el resto por prioridad.
Una Epic `Proposed`, que espera a otra de la que depende o que te espera a ti se salta, y el agente dice por qué. Si no hay lista y dos
Epics podrían empezar, el agente te pregunta una vez; la opción 1 escribe la lista completa y nada vuelve a preguntar. Cambiar el orden
nunca toca una Story que ya está In Progress.

`.gtt/scripts/gtt-check-backlog.sh` verifica la estructura de forma
determinista — IDs únicos de Epic/Story, valores de estado válidos, una Epic
en `Planned`, `In Progress` o `Completed` lleva su `Goal` y su `Approved`, una
Epic `Completed` no tiene Stories abiertas. Informa, sin fallar, una Story en
`Done` sin `Closed` y Stories en curso bajo una Epic todavía `Proposed`. No
aprueba nada. Si una Epic es real, vigente y refleja el trabajo en curso es un
juicio que hace la skill `gtt-audit`.

## Gobierno y observación: los dos planos

> **GTT gobierna los límites. El ADE hace el trabajo.**

GTT no existe para aprobar cambios ordinarios de código. Existe para proteger
el diseño, la intención, la arquitectura y las restricciones de la persona
mientras el ADE trabaja por su cuenta dentro de ellos.

| | Gobierno | Trabajo |
| --- | --- | --- |
| Responde | Qué debe ser el sistema | Qué está pasando realmente |
| Contiene | intención, arquitectura, restricciones, ADRs, Epics, los límites, el freeze | implementación, tests, refactors, commits, Stories |
| Quién decide | la persona — siempre | el ADE — sin aprobación para el trabajo ordinario |
| Lo que hace GTT | propuestas, paquetes de promoción, freeze | observación |

**El freeze no congela el código.** Hace que el diseño que aprobaste sea la
autoridad y registra una línea base (cuándo, quién, commit, digest del estado
gobernado). El código sigue cambiando. No existe el unfreeze: después de
promover un cambio gobernado, ejecutar `gtt-freeze.sh` otra vez registra una
línea base nueva y conserva la anterior como historial.

**Durante el trabajo GTT observa; no aprueba.**
`.gtt/scripts/gtt-observe.sh` compara el proyecto con el estado gobernado
congelado — Git, el sistema de archivos, los manifiestos de dependencias, el
registro de GTTGuard: hechos calculados, nunca la opinión de un modelo — e
informa solo lo que importa:

| Nivel | Qué pasa |
| --- | --- |
| `NOTICE` | se registra; nunca se anuncia |
| `WARNING` | se anuncia una vez y se registra; el trabajo continúa |
| `GOVERNANCE` | se anuncia una vez y se registra; el trabajo continúa; decides antes del próximo freeze |
| `BLOCKING` | la operación afectada se detiene, y la validación falla, hasta que se corrija |

Solo `BLOCKING` interrumpe el trabajo, y algo es `BLOCKING` únicamente porque
el estado gobernado lo dice — una regla que ratificaste en el bloque
`gtt-boundaries` de `gtt-domain/context/stack.md`, o una observación que
rechazaste. Un detector que solo encuentra algo inusual nunca bloquea.

```text
@gtt · Observation
⚠ OBS-0003 WARNING    B-003  package.json#kafkajs
    new dependency `kafkajs`
    guards: Stack at a glance (section 1)
    work continues
```

Las observaciones quedan en el backlog de gobierno
(`gtt-domain/governance-backlog.json`), así que nada se pierde y nada se
informa dos veces. Decides sobre ellas cuando quieras:

```bash
bash .gtt/scripts/gtt-observe.sh backlog
bash .gtt/scripts/gtt-observe.sh accept OBS-0003 --by <tú> --apply   # queda así
bash .gtt/scripts/gtt-observe.sh reject OBS-0003 --by <tú> --apply   # la validación falla hasta que desaparezca
bash .gtt/scripts/gtt-observe.sh defer  OBS-0003 --by <tú> --apply   # más adelante
```

La observación corre en cada inicio de sesión (a través de `gtt-status.sh`),
después de una escritura en los ADEs que tienen hook posterior, y en la
validación y el CI. El primer control que comparten todos los ADEs es el hook
de pre-commit de Git — tu decisión, un comando:
`bash .gtt/scripts/gtt-git-hook.sh install --apply`. Se puede saltar con
`git commit --no-verify`: la capa garantizada es el CI (`gtt-validate.sh` y
`gtt-check-stack.sh` sobre el pull request).

Descripción completa: [`.gtt/docs/docs.md`](docs.md#the-two-planes-governance-and-observation).

---

## Dónde vive cada cosa: fuentes, diseño, backlog

```text
docs/sources/<ID>/vN/            la fuente original: copiada, versionada, inmutable    (evidencia)
gtt-domain/context/              arquitectura, stack, restricciones                    (gobernado)
gtt-domain/adr/                  solo decisiones arquitectónicamente significativas    (gobernado)
gtt-domain/context/design/       el diseño de solución: un archivo por Epic            (gobernado)
gtt-domain/backlog.md            Epics (intención aprobada) · Stories (plan del ADE)   → citan el diseño
código
```

- **Las fuentes** se registran con `bash .gtt/scripts/gtt-source.sh add <archivo> --id <ID> --apply`, que copia
  el archivo, registra su hash y lo vuelve inmutable; una versión nueva queda al lado de la anterior. Las citas
  se pueden verificar: `[FUENTE: D:§3.4]` tiene que coincidir con un encabezado de la fuente. `gtt-source.sh map` muestra
  cada documento del proyecto, las Epics que salen de él (una Epic nombra los suyos con `**Source:** <ID o ruta>`) y lo
  que está pendiente; después del freeze registrar un documento es tu acto, y un documento para construir sin Epic
  abre su solicitud en la bandeja en el mismo acto.
- **El diseño de una Epic** es su especificación completa (datos, reglas, flujos, interfaces y ejemplos),
  traspasada desde las fuentes y citada, nunca resumida. `gtt-design.sh scaffold EPIC-NNN --apply` lo inicia,
  `gtt-check-design.sh` comprueba que esté completo, y tú lo apruebas junto con la Epic:
  `bash .gtt/scripts/gtt-approve.sh EPIC-NNN`.
- **Cómo se lee.** Story → `Implements:` → diseño → arquitectura o ADR → la sección citada de la fuente.
  Una Story se construye leyendo la Story y el diseño; la fuente se abre solo para verificar una cita.
- **Dos rutas de cambio, tres niveles de control.** La *arquitectura* cambia con un ADR. La *especificación*
  (el diseño de una Epic) se prepara y se promueve con un comando, queda como `CHANGE-…` en el change log del
  mapa y no lleva ADR. El *trabajo* (Stories y código) es del ADE, sin aprobación. Después de un freeze, las dos
  rutas terminan en uno nuevo, tomado en la misma confirmación.

## Continuidad, revisión y Git

Tres cosas, todas calculadas desde el repositorio y ninguna desde una conversación:

- **`bash .gtt/scripts/gtt-review.sh`** es la única superficie de revisión: qué cambió desde la rama
  por defecto, qué toca, qué es riesgoso, qué debes decidir, la última validación y el siguiente
  paso, en doce líneas como máximo. `--files` lista los archivos; `--gate` dice si hay una condición
  `BLOCKING` abierta y si el tamaño del cambio amerita una revisión humana. Nunca afirma que el
  diseño sea correcto. `gtt-domain/session.md` empieza con ese mismo bloque, así que el traspaso
  entre sesiones y tu revisión son una sola cosa.
- **Un checkpoint** (`gtt-checkpoint.sh`, que llama el hook de fin de turno de cada ADE) regenera
  `gtt-domain/session.md` cuando el trabajo cambió. Nunca es un commit, y no hace nada si nada
  cambió. Otro ADE retoma el proyecto desde ese archivo, no desde el historial de un chat.
- **`gtt-domain/workflow.md`** es donde dices cómo se usa Git aquí: si el ADE puede hacer commits
  (`on-request` por defecto, `allowed` o `never`), la convención de commits, las ramas y los tags, y
  el tamaño a partir del cual se recomienda una revisión. Solo tú lo editas. Sin ese archivo el ADE
  hace commit solo cuando se lo pides, y GTT nunca hace commits, tags, ramas ni push.

Un cambio que necesita tu autorización llega como un único set de promoción; lo aplicas con
`bash .gtt/scripts/gtt-promote.sh <name>`, que muestra el diff, pregunta `[s/N]` e imprime cómo deshacerlo.

## Artefactos protegidos (GTTGuard)

`gtt-domain/backlog.md` gobierna *qué* se construye. GTTGuard gobierna *qué
partes del código ya existente un agente nunca puede tocar por su cuenta*
— un archivo, una clase o un método. Es un mecanismo hermano de L0/L1, no
una copia: protege código L3 que tú decides proteger, y su modelo de
promoción es deliberadamente más liviano que el Límite Humano de Promoción
de arriba.

Marcá una declaración y GTT hace el resto:

```java
@GTTGuard(reason = "Cálculo financiero", source = "ADR-021")
public PaymentResponse calculatePayment(...) { ... }
```

```text
El desarrollador agrega @GTTGuard
        ↓
.gtt/scripts/gtt-guard-sync.sh lo detecta, resuelve el símbolo de forma determinista
        ↓
.gtt/protection/registry.yaml se regenera (derivado — nunca editado a mano)
        ↓
.gtt/scripts/gtt-check-protection.sh lo valida en CI
        ↓
.claude/hooks/protect-guard.py bloquea una edición autónoma en tiempo real
```

`getPayment()` junto a un `calculatePayment()` protegido en el mismo
archivo permanece libremente editable — solo se bloquea el tramo resuelto
del símbolo marcado, y el hook falla de forma segura bloqueando el archivo
completo si esa resolución alguna vez es ambigua. Solicitar un cambio a un
artefacto protegido pasa por `gtt-propose-change` (formulario 5): una vez
que lo apruebas **en la conversación**, el agente lo implementa directamente
y vuelve a sincronizar el registro — sin ADR, sin script, a propósito.

El bloqueo en tiempo real existe hoy en Claude Code. Kiro, Codex y GitHub
Copilot dependen del CI gate (`gtt-check-protection.sh`) más una nota en el
plano de instrucciones, el mismo respaldo honesto que ya se usa para la
condición de dos regímenes de `gtt-domain/context/`/`gtt-domain/adr/`.

Mecanismo completo: `AGENTS.md` → *Protected artifacts (GTTGuard)*.
Procedimientos: `.claude/skills/gtt-guard/SKILL.md` y
`.claude/skills/gtt-propose-change/SKILL.md`.

---

## Mantener el mapa honesto

Cuatro mecanismos, del más débil al más fuerte:

| Mecanismo | Qué hace |
| --- | --- |
| `AGENTS.md` | Establece que un ADR que no declara su efecto sobre el mapa está incompleto |
| Skill `gtt-adr` | Exige un delta del stack antes/después y una fila de historial |
| Skill `gtt-audit` | Verifica las vistas contra manifests, grafo real de imports y reglas de alertas |
| `.gtt/scripts/gtt-check-stack.sh` | **Hace fallar el build** cuando cambia un ADR y el mapa no cambia |

Los tres primeros son instrucciones o procedimientos y dependen parcialmente del comportamiento del modelo. El cuarto es enforcement determinista.

---

## Principio de diseño

Coloca cada preocupación en el plano que puede hacerla cumplir.

| Plano | Mecanismo | Garantía | Coste de contexto |
| --- | --- | --- | --- |
| Control | `permissions.deny` + hook PreToolUse | Determinista | Cero |
| Build | CI gate en `.gtt/scripts/` | Determinista, al hacer merge | Cero |
| Instrucción | `AGENTS.md`, `.claude/rules/` | Probabilística | Tokens |
| Procedimental | `.claude/skills/` | Bajo demanda | Cero hasta invocarse |

**Todo lo que pueda hacerse cumplir en el plano de control no debería expresarse solamente como una instrucción.**

Por ejemplo, escribir “la IA no debe modificar los archivos de arquitectura” en el contexto consume tokens en cada sesión y solo ofrece una garantía probabilística. Bloquear la escritura en el plano de control la hace determinista sin consumir contexto.

Las instrucciones siguen siendo necesarias para el trabajo que requiere juicio: decidir si un cambio es arquitectónico, si la implementación contradice el contexto o si una abstracción está justificada.

El segundo principio se deriva de esto: **la capa determina tanto quién puede editar como cuándo se carga**. Solo las reglas y restricciones críticas deben cargarse al inicio; el conocimiento más amplio queda disponible bajo demanda.

---

## Estructura

```text
AGENTS.md                       # reglas centrales portables
readme-gtt.md                   # inicio rápido; esta guía es .gtt/docs/guide.es.md
readme-gtt.es.md                # espejo en español
SOURCE-BRIEF.*                  # diseño original, preservado tras el bootstrap
│
.gtt/                           # MOTOR DE GTT — maquinaria, estado derivado, documentación propia de GTT
├── README.md                   # README operativo orientado al proyecto
├── scaffold/manifest.yaml      # la definición canónica y declarativa del scaffold (layout versión 2)
├── index/                      # identidad de artefactos (artifacts.json) + índice técnico derivado
├── protection/                 # registry.yaml de GTTGuard — derivado, nunca editado a mano
├── session-adapters/           # declaraciones de Session Memory por ADE (solo datos)
├── methods/                    # Method Packs - los métodos de desarrollo que GTT gobierna, y el formato del Method Lock
├── docs/                       # documentación propia de GTT
│   ├── index.md                # mapa de todos los archivos — comienza aquí
│   ├── installation.md         # procedimientos detallados de instalación (+ installation.es.md)
│   ├── usage.md                # el flujo normal de desarrollo (+ usage.es.md)
│   ├── method-plans.md         # Light / Medium / Hard / Team en palabras claras (+ method-plans.es.md)
│   ├── gtt-completion.md       # registro durable de finalización del bootstrap
│   ├── evidence.md
│   ├── docs.md                 # metodología, portabilidad, migración
│   └── session-adapter-contract.md
└── scripts/
    ├── gtt-check-stack.sh       # CI gate
    ├── gtt-check-adapter.sh     # valida que el adaptador instalado coincide con la matriz
    ├── gtt-check-backlog.sh     # valida la integridad estructural de gtt-domain/backlog.md
    ├── gtt-check-protection.sh  # valida el registro de GTTGuard
    ├── gtt-guard-sync.sh        # regenera el registro de GTTGuard desde los marcadores en el código
    └── gtt_guard.py             # motor compartido de GTTGuard (detección, resolución, registro)
│
gtt-domain/                     # EL DOMINIO GOBERNADO POR GTT-METHOD
├── context/                    # L0 — contexto gobernado
│   ├── stack.md                # mapa de arquitectura con siete vistas
│   ├── architecture.md
│   ├── solution-vision.md
│   ├── principles.md
│   ├── constraints.md          # restricciones siempre disponibles
│   └── glossary.md
├── adr/                        # L1 — decisiones aceptadas
├── proposals/                  # borradores gobernados pendientes de decisión humana
├── backlog.md                  # línea de desarrollo — Epics, Stories, foco actual
├── session.md                  # estado operativo derivado — nunca autoridad
└── .frozen                     # marcador de freeze, escrito por gtt-freeze.sh
│

# abajo: el catálogo de adaptadores que distribuye esta fuente — un proyecto
# instalado recibe los que necesitan sus ADE participantes, elegidos al momento del bootstrap
│
.claude/                        # adaptador de Claude Code
├── CLAUDE.md
├── settings.json
├── hooks/protect-l0.py
├── hooks/protect-guard.py      # bloqueo en tiempo real de GTTGuard
├── hooks/governed-sentinel.py  # restaura el diseño congelado si un comando lo cambió
├── rules/
└── skills/
    ├── gtt-bootstrap
    ├── gtt-propose-change
    ├── gtt-adr
    ├── gtt-audit
    └── gtt-guard
│
.kiro/steering/                 # adaptador de Kiro
│
.github/instructions/gtt.instructions.md # adaptador de GitHub Copilot
```

### Por qué algunos archivos permanecen en la raíz

`.claude/`, `.kiro/` y `.github/instructions/gtt.instructions.md` permanecen en la raíz porque estas herramientas descubren su configuración en ubicaciones determinadas. Moverlos dentro de `.gtt/` puede hacer que dejen de cargar silenciosamente las reglas y skills previstas. Solo se instala el que corresponde a tu adaptador resuelto — ver [Adaptadores de ADE](#adaptadores-de-ade).

`AGENTS.md` permanece en la raíz porque Kiro, Codex y Copilot lo leen por convención.

`readme-gtt.md`/`.es.md` permanecen en la raíz porque son los puntos de entrada humanos — lo primero que cualquiera que abra el proyecto debería poder encontrar, no algo enterrado bajo `.gtt/docs/`.

`SOURCE-BRIEF.*` permanece en la raíz por la misma razón: es el diseño original del Solution Designer, en sus propias palabras, y debe ser tan descubrible como los READMEs.

El dominio gobernado está en `gtt-domain/`, aparte del Motor, porque es el estado gobernado del propio proyecto, no maquinaria de GTT — ver [Higiene del workspace](#higiene-del-workspace). El Motor y la documentación propia de GTT permanecen en `.gtt/`.

---

## Capas de contexto

| Capa | Contenido | Política | Carga |
| --- | --- | --- | --- |
| L0 | `gtt-domain/context/` | Solo propuesta | Bajo demanda, excepto `constraints.md` |
| L1 | `gtt-domain/adr/` | Propuesta con revisión | Bajo demanda |
| L2 | `.gtt/docs/` | Editable con revisión | Nunca automáticamente |
| L3 | `src/`, `tests/`, pipelines, IaC | Editable | Según necesidad |

---

## Primeros pasos

1. Copia el núcleo portable — `AGENTS.md`, `readme-gtt.md`, `readme-gtt.es.md`, `.gtt/` (el Motor, incluyendo `.gtt/scripts/`, `.gtt/docs/` y `.gtt/scaffold/manifest.yaml`) y el esqueleto del dominio gobernado (`gtt-domain/context/`, `gtt-domain/adr/`, `gtt-domain/proposals/`, `gtt-domain/backlog.md`) — en la raíz del proyecto, más únicamente el adaptador correspondiente a tu ADE: `.claude/` (incluyendo `.claude/CLAUDE.md`) para Claude Code, `.kiro/` para Kiro, `.github/instructions/gtt.instructions.md` para GitHub Copilot, o nada adicional para Codex. Ver [Adaptadores de ADE](#adaptadores-de-ade); no copies los demás adaptadores "por las dudas".
2. Nada que agregar a tu `.gitignore`: GTT ignora su propio estado local (`gtt-domain/.gitignore`, `.gtt/local/.gitignore`).
3. Ejecuta la skill `gtt-bootstrap` (por ejemplo, “bootstrap GTT” o “set up GTT”) en lugar de completar `gtt-domain/context/` manualmente — realiza el paso 1 anterior por ti, de forma determinista.
4. Si prefieres crear el contexto manualmente, comienza con `gtt-domain/context/stack.md`. Deja una celda vacía en vez de adivinar; un dato desconocido explícito es mejor que una decisión inventada.
5. Ajusta los globs `paths:` de `.claude/rules/` al layout del proyecto anfitrión (solo Claude Code).
6. Conecta `.gtt/scripts/gtt-check-stack.sh`, `.gtt/scripts/gtt-check-backlog.sh` y `.gtt/scripts/gtt-check-protection.sh` al CI contra la rama por defecto. En GitHub: `bash .gtt/scripts/gtt-template.sh materialize ci-github-actions --apply`, y después marca el job `gtt` como required status check (ver `.gtt/docs/installation.es.md` → *Instalar el CI gate*).
7. Ejecuta una sesión e inspecciona `/context`. Solo deberían cargarse automáticamente las reglas centrales y las restricciones esperadas.
8. Verifica el guardrail: pide al agente editar un archivo protegido, como `gtt-domain/context/stack.md`. La escritura debe ser bloqueada por el mecanismo de enforcement correspondiente y no simplemente desaconsejada.
9. Verifica los adaptadores: `.gtt/scripts/gtt-check-adapter.sh` confirma que cada ADE participante tiene una integración intacta (contra `.gtt/ade.json`).
10. Revisa el contexto terminado y ejecuta `.gtt/scripts/gtt-freeze.sh` para ratificarlo.

### Actualización al modelo de dos regímenes

Si actualizas un proyecto creado antes de que existiera el modelo de dos regímenes, ejecuta:

```bash
./.gtt/scripts/gtt-freeze.sh
```

inmediatamente después de la actualización cuando `gtt-domain/context/` ya contenga contenido real. Hasta que exista el marcador de freeze, ese contexto puede seguir siendo escribible por el agente.

Mapa completo de archivos: [`.gtt/docs/index.md`](index.md) · Migración: [`.gtt/docs/docs.md#migrating-from-gtt-v1`](docs.md#migrating-from-gtt-v1)

---

## Compatibilidad con herramientas

| Capacidad | Claude Code | Kiro | Codex | GitHub Copilot |
| --- | --- | --- | --- | --- |
| Reglas centrales portables | mediante import | nativo | nativo | nativo (`AGENTS.md`) + `.github/instructions/gtt.instructions.md` |
| Carga condicional | `paths:` | `inclusion: fileMatch` | `AGENTS.md` anidados | ninguna — solo a nivel repo |
| Procedimientos bajo demanda | Skills | `inclusion: manual` | prompt | prompt |
| Bloqueo determinista de escritura | sí | hook pre-tool, sin verificar en el ADE; CI gate | globs de configuración | hook pre-tool (cloud agent y CLI), sin verificar; CI gate |
| Contexto gobernado + CI gate | sí | sí | sí | sí |
| Bloqueo en tiempo real de GTTGuard | sí — `protect-guard.py` | no — solo CI gate | no — solo CI gate | no — solo CI gate |

Claude Code soporta el conjunto completo de adaptadores, y es el único ADE cuyo bloqueo en tiempo real está verificado. Kiro y GitHub Copilot reciben un hook pre-tool construido a partir de su documentación y no verificado dentro de ellos; Kiro no lee reglas de permisos desde un repositorio, así que el `permissions.yaml` que GTT traía ahí no protegía nada y ahora es una plantilla que instala el humano (`.gtt/scaffold/ade/kiro-permissions.yaml`). Codex mantiene el modelo de protección de escritura pero tiene menos controles de carga condicional, y solo lee los primeros 32 KiB de `AGENTS.md`. GitHub Copilot lee `AGENTS.md`, `.github/copilot-instructions.md` y `.github/instructions/**/*.instructions.md`; el archivo de GTT es `.github/instructions/gtt.instructions.md`. Para todos los ADEs salvo Claude Code, el CI gate es la capa que se sostiene.

Detalles y notas de portabilidad: [`.gtt/docs/docs.md`](docs.md#portability-claude-code-kiro-codex-copilot-cursor-openhands-antigravity)

### Cambiar de ADE más adelante

El bootstrap instala solo los adaptadores de los ADE que elegiste — ver
[Adaptadores de ADE](#adaptadores-de-ade). No hay nada que podar el primer día.
Sumar, quitar o cambiar la prioridad de un ADE más adelante se hace con
`gtt-ade.sh`, nunca borrando directorios a mano: sabe exactamente qué archivos
instaló GTT (`.gtt/ade.json` guarda un registro con hashes) y no toca tu propia
configuración de ADE. Todo comando es un ensayo hasta `--apply`:

```bash
# Sumar Copilot junto a los ADE que ya usas
bash .gtt/scripts/gtt-ade.sh install --from <catálogo del bootstrap> --participating claude,copilot --primary claude
# Hacer Primario a otro ADE participante (un identificador de flujo; no se mueve ninguna autoridad)
bash .gtt/scripts/gtt-ade.sh set-primary copilot --apply
# Dejar de usar Kiro: elimina solo los archivos que GTT instaló para él y conserva los tuyos
bash .gtt/scripts/gtt-ade.sh remove kiro --apply
# Actualizar todos los overlays participantes tras actualizar el Bootstrap (nunca pisa ediciones locales)
bash .gtt/scripts/gtt-ade.sh update --from <nuevo catálogo del bootstrap> --apply
```

Para un proyecto instalado antes del soporte multi-ADE, ejecuta una vez
`gtt-ade.sh adopt` para registrar el ADE existente; nada más cambia.

**Nunca elimines `AGENTS.md`.** Contiene las reglas centrales portables. Claude Code las importa; Kiro, Codex y Copilot las leen de forma nativa.

Eliminar `.claude/` elimina su capa local de enforcement. En Kiro el hook pre-tool no está verificado y el repositorio no lleva reglas de permisos que Kiro lea, así que lo que se sostiene es el CI gate. En Codex o Copilot, usa archivos `AGENTS.md` anidados cuando necesites reglas con alcance:

```text
AGENTS.md
src/AGENTS.md
infra/AGENTS.md
```

---

## Lo que mantienes

- `gtt-domain/context/` y `gtt-domain/adr/`: se aplican mediante el proceso gobernado y, una vez congelados, no deben ser escritos directamente por un agente.
- `gtt-domain/backlog.md`: el objetivo y el alcance de una Epic cambian vía el Bandeja (tu decisión; Epics y Stories llevan `Origin`, las Epics `Priority`); las Stories son el plan de trabajo del agente y cambian libremente, sin aprobación.
- `docs/ideas/` (`gtt idea add`): tu puerta de entrada cuando deba cambiar una decisión gobernada o la línea de desarrollo comprometida.
- `SOURCE-BRIEF.*`: se escribe una vez durante el bootstrap y se conserva como fuente original, en la raíz del proyecto.
- Los adaptadores de tus ADE participantes (`.claude/`, `.kiro/`, `.github/instructions/gtt.instructions.md`), `.gtt/ade.json` (escrito solo por `gtt-ade.sh`) y `.gtt/scripts/`: activos de runtime/integración de GTT que normalmente requieren pocos cambios, aparte de la configuración de rutas.
- `.gtt/protection/registry.yaml`: nunca se mantiene a mano — se regenera desde los marcadores `@GTTGuard` en el código mediante `.gtt/scripts/gtt-guard-sync.sh`. Tu parte es poner/quitar el marcador; el registro sigue.

---

## Requisitos

Claude Code, Kiro, Codex o GitHub Copilot.

El hook de protección (Claude Code) necesita `python3`, presente por defecto en Linux y macOS. El CI gate necesita `git` y `bash`.

---

## Evolución

GTT es una metodología en evolución centrada en la gobernanza del contexto en el desarrollo asistido por IA. El trabajo futuro puede extenderla a soluciones de software, nube e infraestructura, sistemas agénticos, documentación y gobernanza del conocimiento, preservando el principio central:

> **El contexto es la Fuente de Verdad.**

Relacionado: [GTT Framework](https://github.com/GTT-Community/gtt-method) — metodología, whitepapers, principios y modelo de gobernanza.

Comunidad: [GTT Community (ES)](https://gtt-community.github.io/es/) · [gtt-docs](https://github.com/GTT-Community/gtt-docs)

---

## Licencia

Apache License 2.0.

Eres libre de usar, modificar y distribuir este trabajo, incluso comercialmente, según los términos de la licencia, que además otorga una licencia de patentes.

**Atribución:** Copyright © 2026 Moisés Griott. Mantenido por **GTT Community**.

[Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0)

---

**GTT Community** · Governance Through Thinking
