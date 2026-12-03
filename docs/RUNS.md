# Guía para ejecutar una run nueva desde la terminal

Esta guía describe cómo ejecutar una nueva Change Request (CR) en la fábrica, desde su creación
hasta la decisión humana de release. Los agentes analizan, planifican, implementan y revisan; las
personas responsables toman las decisiones de los gates.

Consulta también el [contrato del repositorio](../AGENTS.md), el [diseño de la fábrica](./FACTORY.md)
y los [roles humanos](./ROLES.md). Ejecuta los comandos desde la raíz del repositorio, en una
terminal Bash o Zsh de macOS.

## 1. Preparar una run nueva

Las runs de `CR-001` a `CR-006` ya existen. El ejemplo usa `CR-007`; confirma que el ID que elijas
no esté ocupado. Las runs nuevas deben empezar desde `main` y con el árbol de trabajo limpio.

```bash
git switch main
git status --short --branch
uv sync
uv run python scripts/verify_repo.py
```

Confirma que estás en `main`, que no tienes cambios locales pendientes y que la verificación termina
correctamente. Si hay cambios locales, detente y revísalos; no los borres ni los sobrescribas para
iniciar la run.

## 2. Crear el Change Request

Este ejemplo es deliberadamente ambiguo para probar la intervención del Product Owner durante
Intake. Antes de crearlo, comprueba que no haya ningún archivo fuente con el ID `CR-007`:

```bash
if find change_requests -maxdepth 1 -name 'CR-007-*.md' -print -quit | grep -q .; then
  echo "El archivo ya existe; elige otro ID o revisa el CR existente."
  exit 1
fi

cat > change_requests/CR-007-priority-waitlist.md <<'EOF'
# CR-007 — Priority on event waitlist

## Goal
Some users should receive priority when joining popular events.

## Acceptance Criteria
- AC-CR007.1: eligible users receive priority on the waitlist when an event is full.

## Constraints
Do not invent who is eligible, what makes an event popular, or how priority ties are handled.
EOF
```

La solicitud no define quiénes son elegibles, qué significa “popular” ni cómo resolver empates.
Por eso se espera que Intake pida una aclaración antes de que el Planner continúe. Si quieres
probar solo la aprobación del plan, utiliza una CR distinta con reglas de negocio suficientemente
definidas.

## 3. Configurar Gemini y comprobar el entorno

Guarda la clave de Google únicamente en `.env`; no la incluyas en la CR, la evidencia ni el
repositorio:

```bash
test -f .env || cp .env.example .env
nano .env
```

Añade `GOOGLE_API_KEY` y guarda el archivo. No compartas la clave en el chat.

Comprueba el entorno y que el directorio de la run esté libre:

```bash
uv run python scripts/preflight.py --cr CR-007
```

Opcionalmente, comprueba qué modelo responde:

```bash
uv run python scripts/preflight.py --ping --cr CR-007
```

`--ping` realiza solicitudes reales a Gemini y consume cuota. Configura en `.env` el `FACTORY_MODEL`
que indique el preflight, si es distinto del modelo predeterminado. Antes de ejecutar agentes en
vivo, habilita explícitamente las llamadas en la terminal actual:

```bash
export FACTORY_ALLOW_LIVE=1
export FACTORY_AGENT_MODE=live
```

Si Semgrep no está disponible, el scanner puede quedar como `SKIPPED`; comprueba su evidencia en la
run en vez de asumir que se ejecutó.

## 4. Iniciar la run y ejecutar Intake/Planner

```bash
uv run python scripts/start_run.py CR-007
uv run python scripts/run_planning.py CR-007
uv run python scripts/show_run.py CR-007
```

Lee el informe de Intake y, si hace falta, revisa el contexto que recibieron los agentes:

```bash
cat runs/CR-007/01-intake-report.md
uv run python scripts/show_context.py CR-007
```

Si el estado es `AWAITING_CLARIFICATION`, detente y espera la decisión del Product Owner. Si el
estado es `AWAITING_PLAN_APPROVAL`, puedes pasar a la revisión humana del plan. Ante un error o un
estado inesperado, revisa la evidencia y [FACTORY.md](./FACTORY.md) antes de continuar.

## 5. Registrar la aclaración del Product Owner

Cuando Intake solicite aclaración, el Product Owner define las reglas que faltan y registra su
decisión. El texto siguiente es solo un ejemplo: sustitúyelo por la decisión real de la persona.

```bash
uv run python scripts/approve_gate.py CR-007 requirements APPROVED \
  "Definir aquí quién tiene prioridad y cómo se resuelven los empates." \
  --by "Nombre Apellido" --role product_owner
```

Después vuelve a ejecutar la planificación. El runner repetirá Intake con la aclaración registrada
y, si Intake recomienda continuar, ejecutará el Planner:

```bash
uv run python scripts/run_planning.py CR-007
cat runs/CR-007/01-intake-report.md
uv run python scripts/show_run.py CR-007
```

Confirma que Intake incorporó la respuesta y que la run llegó a `AWAITING_PLAN_APPROVAL`.

## 6. Revisar y decidir sobre el plan

El Tech Lead revisa el plan y comprueba que contemple los criterios de aceptación, las restricciones,
la arquitectura, los archivos y las pruebas necesarias, sin inventar reglas de negocio.

```bash
cat runs/CR-007/03-implementation-plan.md
uv run python scripts/show_run.py CR-007
```

Si el plan es aceptable, el Tech Lead puede aprobarlo con condiciones concretas. Las condiciones
llegan a los agentes como instrucciones. Usa `--scope-files` solo cuando las condiciones necesiten
archivos que el plan no declaró:

```bash
uv run python scripts/approve_gate.py CR-007 plan APPROVED \
  "Condiciones acordadas para la implementación." \
  --by "Nombre Apellido" --role tech_lead
```

Ejemplo opcional con archivos adicionales autorizados:

```bash
uv run python scripts/approve_gate.py CR-007 plan APPROVED \
  "La API debe responder 409 ante duplicados." \
  --by "Nombre Apellido" --role tech_lead \
  --scope-files campusflow/api.py campusflow/repository.py
```

**Importante sobre `MODIFIED`:** el repo registra esa decisión y pasa a `PLAN_CHANGES_REQUESTED`,
pero no proporciona un comando para editar y volver a presentar el plan desde ese estado. No
ejecutes el Coder ni cambies el estado manualmente. Detente y acuerda con el responsable cómo
proceder; para una primera run, continúa solo si el Tech Lead puede aprobar un plan aceptable con
condiciones. `REJECTED` también detiene el flujo; `DEFERRED` deja el plan esperando otra decisión.

## 7. Ejecutar implementación y verificación

Con el plan aprobado:

```bash
uv run python scripts/run_coding.py CR-007
uv run python scripts/show_run.py CR-007
cat runs/CR-007/07-verification.txt
```

El runner crea la rama `cr/CR-007` o cambia a ella si ya existe. La verificación determinista ejecuta
pytest, Ruff y la protección contra el debilitamiento de pruebas. No continúes a Review mientras la
verificación no haya pasado.

### Si la verificación de implementación falla

Después de agotar sus reintentos, el estado queda en `VERIFICATION_FAILED`. El Tech Lead puede
registrar guía nueva y reanudar coding:

```bash
uv run python scripts/amend_plan.py CR-007 \
  "Indicación concreta de qué debe hacerse de forma distinta." \
  --by "Nombre Apellido" --role tech_lead
uv run python scripts/run_coding.py CR-007
```

Como alternativa, una persona puede corregir el código en `campusflow/` o `tests/` y luego registrar
la corrección para que pase por la misma verificación. `record_fix.py` solo se permite en
`VERIFICATION_FAILED`, `FIX_VERIFICATION_FAILED` o `CODING_COMPLETE`, y requiere que el plan ya
esté aprobado:

```bash
uv run python scripts/record_fix.py CR-007 \
  "Qué se corrigió y por qué." \
  --by "Nombre Apellido" --role tech_lead
```

`record_fix.py` no hace la edición: primero la persona corrige el código y después ejecuta el
comando. También acepta el rol `reviewer`. Si falla la verificación de una corrección autorizada
durante la etapa de fixes (`FIX_VERIFICATION_FAILED`), `amend_plan.py` puede registrar guía nueva y
se reanuda con `run_fix.py`, no con `run_coding.py`.

## 8. Ejecutar la revisión independiente

Con `VERIFICATION_PASSED`, ejecuta Reviewer y Security:

```bash
uv run python scripts/run_review.py CR-007
uv run python scripts/show_run.py CR-007
```

Revisa `08-review-report.md`, `09-security-report.md` y los resultados de los scanners en
`07a-semgrep.txt`, `07b-pip-audit.txt` y `07c-secret-scan.txt`. Si como Reviewer humano detectas
un problema que los agentes omitieron, puedes registrarlo con [raise_finding.py](../scripts/raise_finding.py).

## 9. Decidir findings y, si corresponde, corregirlos

Cada finding debe tener una decisión humana. Usa el ID que aparece en el informe y en
`runs/CR-007/findings.json`; puede tener prefijo `RF`, `SEC`, `SCAN`, `SCOPE` o `HF`.

| Decisión | Efecto |
|---|---|
| `ACCEPTED` | Autoriza corregir el finding. |
| `MODIFIED` | Autoriza una corrección limitada o ajustada según el motivo registrado. |
| `REJECTED` | No autoriza una corrección; el Reviewer considera que el finding no debe tratarse como problema. |
| `DEFERRED` | No autoriza una corrección en esta run; el riesgo puede permanecer. |

Ejemplo para aceptar un finding:

```bash
uv run python scripts/decide_finding.py CR-007 RF-01 ACCEPTED \
  "Explicación de por qué debe corregirse." \
  --by "Nombre Apellido" --role reviewer
```

Repite el comando para **cada** finding. Cuando todos estén decididos, el comportamiento depende de
las decisiones:

- Si uno o más están `ACCEPTED` o `MODIFIED`, la run pasa a `FIX_REQUIRED`. Ejecuta el fix, la
  verificación y la re-revisión:

  ```bash
  uv run python scripts/run_fix.py CR-007
  uv run python scripts/show_run.py CR-007
  uv run python scripts/run_review.py CR-007
  ```

- En la re-revisión, Reviewer y Security deben informar el resultado de cada finding autorizado
  mediante `RECHECK`. Si aparece `NOT_RESOLVED`, el finding vuelve a requerir una decisión humana;
  repite el ciclo que corresponda. Si queda `RESOLVED`, el finding se cierra.
- Si no hay findings autorizados para fix —por ejemplo, todos fueron `REJECTED` o `DEFERRED`— no
  ejecutes `run_fix.py`. El Reviewer aún debe revisar los informes antes de cerrar Review.

**No basta con que todos los findings tengan una decisión.** `approve_gate.py ... review APPROVED`
se bloquea mientras haya findings sin decisión o fixes autorizados que todavía no hayan sido
confirmados en una re-revisión.

Cuando no queden decisiones pendientes ni fixes autorizados sin re-revisar, el Reviewer puede
aprobar el gate:

```bash
uv run python scripts/approve_gate.py CR-007 review APPROVED \
  "Revisé los findings y la evidencia; los fixes autorizados quedaron re-revisados." \
  --by "Nombre Apellido" --role reviewer
```

Si no hubo findings, el Reviewer también debe cerrar explícitamente el gate con este comando,
indicando en el motivo que revisó la evidencia.

## 10. Consolidar evidencia y decidir el release

Después de que Review quede aprobado:

```bash
uv run python scripts/consolidate_evidence.py CR-007
cat runs/CR-007/14-evidence-summary.md
cat runs/CR-007/traceability.md
uv run python scripts/show_run.py CR-007
```

El Release Manager revisa la recomendación y la evidencia. La recomendación `READY` o `NOT READY`
no sustituye su decisión. Para aprobar:

```bash
uv run python scripts/approve_gate.py CR-007 release APPROVED \
  "Justificación basada en la evidencia revisada." \
  --by "Nombre Apellido" --role release_manager
```

Si decide que el cambio no está listo, puede registrar `REJECTED` en lugar de `APPROVED`, con su
justificación. `MODIFIED` o `DEFERRED` mantienen el gate de release esperando otra decisión.

Comprueba el estado final:

```bash
uv run python scripts/show_run.py CR-007
git status --short --branch
```

El estado máximo de la fábrica es `READY_FOR_HUMAN_MERGE`. Significa que la run llegó al punto en
que una persona puede considerar el merge; **la fábrica no hace merge automáticamente**.

## Recordatorios

- Usa un ID de CR que no tenga ya un archivo fuente ni una run.
- No avances si el estado actual no habilita la siguiente etapa.
- No edites manualmente `factory-state.json` ni otros archivos de evidencia para saltarte un gate.
- Las decisiones humanas requieren el nombre de la persona, el rol correcto y un motivo real.
- `READY_FOR_HUMAN_MERGE` no equivale a que la fábrica haya integrado el cambio: el merge sigue
  siendo responsabilidad humana.
