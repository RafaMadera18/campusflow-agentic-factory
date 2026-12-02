"""A local, static dashboard of the runs: one HTML file built from the evidence on disk.

Nothing here calls a model or a server. For each folder under ``runs/`` it reads the state,
the findings and, when the run was consolidated, ``factory-run.json`` and the decision files, and
shows what a person needs at a glance: where the run is, who decided what, how verification and
the reviews ended, how long it took and links to the evidence. Everything that comes from a file
is escaped, because run evidence contains text written by models.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from . import findings, run_state

DECISION_FILES = (
    ("requirements", "02-human-requirement-decision.json"),
    ("plan", "04-human-plan-approval.json"),
    ("release", "15-release-decision.json"),
)
LINKS = (
    ("summary", "14-evidence-summary.md"),
    ("traceability", "traceability.md"),
    ("run", "factory-run.json"),
    ("plan", "03-implementation-plan.md"),
    ("verification", "07-verification.txt"),
)


def load_runs(runs_dir: Path) -> list[dict]:
    """What the dashboard shows about each run, oldest id first."""
    runs = []
    for folder in sorted(Path(runs_dir).iterdir()):
        if not (folder / run_state.STATE_FILE).is_file():
            continue
        state = run_state.load_state(folder.name, folder.parent)
        summary = _read_json(folder / "factory-run.json")
        index = findings.load_findings(folder)
        runs.append(
            {
                "id": folder.name,
                "status": state["status"],
                "verification": summary.get("verification") or state["verification"],
                "review": summary.get("review") or state["review"],
                "security": summary.get("security") or state["security"],
                "timing": summary.get("timing") or run_state.timing_summary(state),
                "findings": len(index),
                "open_must_fix": sum(_open_must_fix(f) for f in index),
                "interventions": sum(
                    1 for entry in state["history"] if run_state.HUMAN_NOTE.match(entry["note"])
                ),
                "decisions": _decisions(folder),
                "links": [(label, name) for label, name in LINKS if (folder / name).is_file()],
            }
        )
    return runs


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _open_must_fix(finding: dict) -> bool:
    decision = finding["decision"]
    rejected = bool(decision) and decision["decision"] == "REJECTED"
    unresolved = finding["resolution"] != "RESOLVED" and not rejected
    return finding["severity"] == "MUST_FIX" and unresolved


def _decisions(folder: Path) -> list[dict]:
    found = []
    for gate, name in DECISION_FILES:
        data = _read_json(folder / name)
        if data:
            who = {key: data.get(key) for key in ("decision", "decided_by", "role")}
            found.append({"gate": gate, **who})
    for entry in _read_json(folder / "10-human-review-decisions.json").get("decisions", []):
        found.append(
            {
                "gate": f"review {entry.get('finding_id') or ''}".strip(),
                "decision": entry.get("decision") or entry.get("kind"),
                "decided_by": entry.get("decided_by"),
                "role": entry.get("role"),
            }
        )
    return found


def render(runs: list[dict]) -> str:
    cards = "\n".join(_card(run) for run in runs) or "<p>No runs yet.</p>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Factory runs</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f6f6f4;color:#1c1c1a}}
main{{max-width:980px;margin:0 auto;padding:24px 16px}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#666;margin:0 0 20px}}
.run{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:14px 16px;margin:0 0 14px}}
.run h2{{font-size:17px;margin:0 0 8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
.badge{{font-size:12px;padding:2px 8px;border-radius:10px;background:#e8e8e4}}
.ok{{background:#d8efd8}} .warn{{background:#f6e7b8}} .bad{{background:#f3cfcf}}
dl{{display:grid;grid-template-columns:max-content 1fr;gap:2px 14px;margin:8px 0}}
dt{{color:#666}} dd{{margin:0}}
table{{border-collapse:collapse;width:100%;margin:8px 0;font-size:14px}}
td,th{{text-align:left;padding:3px 8px 3px 0;border-bottom:1px solid #eee}}
a{{color:#16569a}} .links a{{margin-right:12px}}
@media (prefers-color-scheme:dark){{body{{background:#161614;color:#e8e8e4}}
.run{{background:#1f1f1c;border-color:#333}}.badge{{background:#333}}
.ok{{background:#244a24}}.warn{{background:#574a1c}}.bad{{background:#5a2424}}
.sub,dt{{color:#aaa}} td,th{{border-color:#2c2c28}} a{{color:#7db4f0}}}}
</style></head><body><main>
<h1>Factory runs</h1>
<p class="sub">Built from <code>runs/</code>; nothing here is typed by hand.</p>
{cards}
</main></body></html>
"""


def _badge(text: str, kind: str = "") -> str:
    return f'<span class="badge {kind}">{escape(str(text))}</span>'


def _kind(status: str) -> str:
    if status in ("PASS", "READY_FOR_HUMAN_MERGE", "APPROVED", "COMPLETE"):
        return "ok"
    if status in ("FAIL", "NOT_READY", "REJECTED", "FINDINGS_OPEN", "CR_REJECTED"):
        return "bad"
    return "warn" if status.startswith(("AWAITING", "VERIFICATION_FAILED", "FIX")) else ""


def _card(run: dict) -> str:
    verification, review, security = run["verification"], run["review"], run["security"]
    v_status = verification["status"] if isinstance(verification, dict) else verification
    v_detail = (
        f"{verification['tests_passed']} tests, lint {verification['lint']}"
        if isinstance(verification, dict) and verification.get("tests_passed") is not None
        else ""
    )
    r_status = review["status"] if isinstance(review, dict) else review
    s_status = security["status"] if isinstance(security, dict) else security
    minutes = round(run["timing"]["elapsed_seconds"] / 60)
    rows = "".join(
        f"<tr><td>{escape(str(d['gate']))}</td><td>{escape(str(d['decision']))}</td>"
        f"<td>{escape(str(d['decided_by']))}</td><td>{escape(str(d['role']))}</td></tr>"
        for d in run["decisions"]
    )
    table = (
        "<table><tr><th>Gate</th><th>Decision</th><th>Who</th><th>Role</th></tr>"
        f"{rows}</table>"
        if rows
        else "<p>No human decision recorded yet.</p>"
    )
    links = "".join(
        f'<a href="{escape(run["id"])}/{escape(name)}">{escape(label)}</a>'
        for label, name in run["links"]
    )
    return f"""<section class="run">
<h2>{escape(run['id'])} {_badge(run['status'], _kind(run['status']))}</h2>
<dl>
<dt>Verification</dt><dd>{_badge(v_status, _kind(v_status))} {escape(v_detail)}</dd>
<dt>Review</dt><dd>{_badge(r_status, _kind(r_status))}</dd>
<dt>Security</dt><dd>{_badge(s_status, _kind(s_status))}</dd>
<dt>Findings</dt><dd>{run['findings']} ({run['open_must_fix']} MUST_FIX open)</dd>
<dt>Human interventions</dt><dd>{run['interventions']}</dd>
<dt>Elapsed (approx.)</dt><dd>{minutes} min</dd>
</dl>
{table}
<p class="links">{links}</p>
</section>"""
