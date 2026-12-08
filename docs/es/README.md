<h1 align="center">project-forge</h1>

<p align="center">
  <strong>Una configuración de Claude Code a medida, justificada y segura para cualquier proyecto — con el equipo de agentes adecuado para su dominio.</strong>
</p>

<p align="center">
  <strong>Idioma:</strong>
  <a href="../../README.md">English</a> |
  <a href="../fr/README.md">Français</a> |
  <a href="../es/README.md">Español</a> |
  <a href="../de/README.md">Deutsch</a> |
  <a href="../pt-BR/README.md">Português (Brasil)</a> |
  <a href="../zh-CN/README.md">简体中文</a> |
  <a href="../ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="Tests" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="Última versión" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="Licencia MIT" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Plugin de Claude Code" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## Índice

- [Por qué project-forge](#por-qué-project-forge)
- [Cómo funciona](#cómo-funciona)
- [Funcionalidades](#funcionalidades)
- [Inicio rápido](#inicio-rápido)
- [Qué se genera en tu proyecto](#qué-se-genera-en-tu-proyecto)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Hoja de ruta](#hoja-de-ruta)
- [Seguridad](#seguridad)
- [Contribuir](#contribuir)
- [Licencia](#licencia)

## Por qué project-forge

Configurar Claude Code para un proyecto implica orientarse entre cientos de skills, hooks, reglas, agentes y servidores MCP. project-forge hace ese trabajo por ti, para **cualquier tipo de proyecto**: una aplicación web, un juego de Roblox, un mod de Minecraft, un vídeo en Blender, un estudio de ingeniería inversa…

1. **Analiza** tu repositorio (código, archivos de configuración, historial de git), o parte de uno vacío.
2. **Te entrevista**, solo sobre lo que el análisis no encontró.
3. **Investiga** lo que ya existe para tu dominio (con tu consentimiento): repositorios de referencia, skills, servidores MCP.
4. **Propone un plan** en el que cada elemento está justificado por el análisis o por una de tus respuestas, con un **equipo de subagentes especializados** construido a partir de lo que tu proyecto debe entregar.
5. **Revisa el plan** con un agente asesor que sugiere mejoras: un rol que falta, una herramienta mejor, pruebas, CI…
6. **Genera** la configuración una vez que la apruebas: `CLAUDE.md`, `.claude/settings.json`, reglas, skills, agentes, hooks.
7. **Adapta skills externos** de catálogos que **tú** eliges, tras cuarentena y análisis de seguridad — nunca se copian tal cual.
8. **Aprende** de tus correcciones mediante un archivo de lecciones protegido.

Objetivo: un Claude lo más autónomo posible, **sin sacrificar nunca la seguridad**, en un repositorio limpio y mantenible. project-forge monta el esqueleto de Claude Code de tu proyecto; no construye el proyecto en sí.

## Cómo funciona

```
Análisis ─► Entrevista ─► Investigación ─► Plan + equipo ─► Asesor ─► Aprobación ─► Generación ─► Controles ─► Skills externos
            (tú)          (opcional, tú)    (verificado)     (tú)      (tú)                         (auto)       (tú, pieza a pieza)
```

| Paso | Quién | Qué ocurre |
|---|---|---|
| Análisis | `analyst` (sonnet) + `explorer` (haiku) | Inventario del repositorio en solo lectura: stack, comandos, estructura. |
| Entrevista | modelo principal | Solo las preguntas que faltan; respuestas guardadas en `.claude/profile.md`. |
| Investigación del dominio | `researcher` (sonnet) | Web, metadatos de GitHub e índice de skills.sh. Solo descubrimiento: no se descarga nada. |
| Plan + equipo | modelo principal + `forge_tool.py team` | Tabla de entregables (herramienta → productor → verificador), roles, skills, reglas, permisos. El equipo se comprueba mecánicamente. |
| Asesor | `advisor` (opus, solo lectura) | Hasta 10 propuestas de mejora, cada una basada en un hecho. Las que conservas cambian el plan o se convierten en **primeras misiones**. |
| Generación | `generator` (sonnet) | Escribe exactamente lo que aprobaste. Nunca sobrescribe un archivo existente en silencio. |
| Controles | `forge_tool.py check` + `reviewer` (sonnet) | Controles mecánicos y revisión hasta el veredicto **APROBADO**. |
| Skills externos | `scout`, `security` (opus), SkillSpector | Commit fijado, cuarentena, análisis, reescritura para tu proyecto, tu aprobación. |

Después escribe `/mission <tarea>`: el Claude principal se convierte en **jefe de proyecto**, despliega el equipo y nunca produce nada por sí mismo.

## Funcionalidades

### Un equipo construido para tu proyecto

- **Compuesto para cada proyecto, nunca a partir de una plantilla fija.** `init` enumera lo que el proyecto debe entregar (código, datos, modelos 3D, sonidos, mapas, documentación…) y, para cada entregable, la herramienta, el rol que lo produce y el rol que lo verifica.
- **Reglas comprobadas**: el modelo adecuado para cada tarea (haiku para el inventario, sonnet para producir y juzgar, opus para la arquitectura y el contenido hostil), herramientas mínimas, ni `Agent` ni red para los roles, `Bash` restringido, los verificadores nunca escriben, al menos un rol que produce y uno que verifica.
- **Skills precargados por rol** (`conventions-projet`, `metier-<rol>`, `outils-<herramienta>`), generados a partir de tu proyecto o adaptados de piezas externas que eliges.
- **Un jefe de proyecto** (`/mission`): planifica, despliega y verifica según tu criterio de «terminado», con tres intentos como máximo por tarea.

### Hooks de seguridad deterministas

Cinco hooks `PreToolUse`, cubiertos por pruebas automáticas en Linux, macOS y Windows:

| Hook | Bloquea |
|---|---|
| `block-destructive` | Borrados recursivos críticos, `sudo`, `git push --force` o hacia `main`, `git reset --hard`, `git clean -f`, formateo de discos, `curl … \| sh`… |
| `protect-secrets` | Cualquier acceso a `.env*`, claves (`*.pem`, `id_rsa*`…) y archivos de credenciales. |
| `confine-to-project` | Cualquier escritura fuera de la carpeta del proyecto. |
| `model-router` | Un agente del plugin lanzado con un modelo distinto del suyo, o una delegación no prevista. |
| `fetch-allowlist` | Cualquier acceso web de un agente del plugin fuera de su lista permitida; las búsquedas que parecen un secreto. |

### Skills externos, nunca copiados a ciegas

- Solo desde catálogos que **tú** eliges; [ECC](https://github.com/affaan-m/ECC) (MIT) se propone, ya marcado, para proyectos de software, con un **kit básico** verificado.
- Commit fijado con `git ls-remote`, huellas SHA-256, cuarentena, el escáner de project-forge y [SkillSpector](https://github.com/NVIDIA/SkillSpector) (pasadas estática y LLM), y después el agente `security` (opus).
- Cada pieza — skill, agente, regla o método de trabajo — se **reescribe** para tu proyecto, se revisa y se registra en `forge.lock.json` con su procedencia.

### Memoria y auditoría

- **`.claude/lessons.md`**: solo lecciones de tus correcciones y de fallos observados, escritas por una única puerta (`forge_lessons.py`) con tu aprobación.
- **`/project-forge:audit`**: vuelve a leer la configuración, las lecciones y el registro de acciones sensibles, y propone correcciones una a una.

## Inicio rápido

Requisitos: un Claude Code reciente, `git`, Python 3.8+ y `bash` (Linux, macOS, o Git Bash / WSL en Windows).

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Después, dentro del proyecto que quieres configurar:

```text
/project-forge:init
```

Opcional, para skills externos: instala [SkillSpector](https://github.com/NVIDIA/SkillSpector), por ejemplo `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`. Sin él, todo lo demás funciona y no se añade ningún skill externo.

Valida el manifiesto y ejecuta las pruebas:

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> La publicación en un marketplace llegará con la primera versión pública.

## Qué se genera en tu proyecto

Solo lo que contiene el plan aprobado, cada archivo con su origen:

```
CLAUDE.md                 # comandos, convenciones, equipo, primeras misiones
.claude/settings.json     # permisos según el nivel de acción
.claude/rules/
.claude/skills/           # skills de los roles, /mission
.claude/agents/           # un agente por rol
.claude/hooks/            # copia opcional de los hooks de seguridad
.claude/profile.md        # respuestas de la entrevista
.claude/lessons.md        # lecciones aprendidas
.claude/forge.lock.json   # lo instalado: procedencia + huella
```

Comprueba una configuración en cualquier momento:

```bash
python3 <ruta-del-plugin>/scripts/forge_tool.py check --project .
```

## Estructura del repositorio

```
project-forge/
├── .claude-plugin/plugin.json   # manifiesto
├── skills/                      # init, interview, generate, research, audit
├── agents/                      # analyst, explorer, generator, scout, researcher,
│                                # security, reviewer, advisor
├── hooks/                       # hooks.json, cinco hooks, lib/ (lógica en Python)
├── scripts/                     # forge_tool.py, forge_quarantine.py, forge_lessons.py
├── registry/allowlist.json      # fuentes permitidas, catálogos propuestos, kit básico
├── tests/                       # pruebas automáticas (GitHub Actions)
└── docs/                        # README traducidos
```

Los documentos de diseño — [VISION.md](../../VISION.md), [SECURITY.md](../../SECURITY.md), [CHANGELOG.md](../../CHANGELOG.md) — están escritos en francés.

## Hoja de ruta

| Versión | Contenido | Estado |
|---|---|---|
| v0.1 | Hooks de seguridad, pruebas, CI | ✅ publicada |
| v0.2 | `init` e `interview`, `analyst` y `explorer`, `model-router` | ✅ publicada |
| v0.3 | `generator`: skills, reglas y agentes a medida | ✅ publicada |
| v0.4 | Skills externos: `research`, `scout`, `security`, SkillSpector, adaptación | ✅ publicada |
| v0.5 | Memoria protegida, registro de acciones sensibles, `audit` | ✅ publicada |
| v0.6 | Equipo del proyecto: investigación del dominio, skills por rol, `/mission`, niveles de autonomía, kit básico de ECC | ✅ publicada (0.6.0) |
| sin publicar | Equipo compuesto para cada proyecto, tabla de entregables, agente asesor, búsqueda en skills.sh | ✅ en `main` |
| v0.7 | Servidores MCP verificados y asignados por rol, zona de contenido hostil | 🚧 siguiente |

## Seguridad

Los hooks reducen mucho los riesgos, pero no lo garantizan todo: ningún sistema impide por completo la inyección de prompts. Qué está protegido, qué no y cómo informar de una vulnerabilidad: [SECURITY.md](../../SECURITY.md).

## Contribuir

Las contribuciones son bienvenidas. Lee [CONTRIBUTING.md](../../CONTRIBUTING.md) (en inglés) y respeta el [código de conducta](../../CODE_OF_CONDUCT.md).

## Licencia

[MIT](../../LICENSE)
