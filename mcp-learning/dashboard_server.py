"""Training Dashboard MCP server (sample data).

Tools that build a training dashboard by TRAINING PROGRAM and BUSINESS UNIT.
All data is synthetic and anonymised (enrolment IDs, no names). The server is
self-contained: no files, no network calls, no real employee records.

Run:      python dashboard_server.py
Endpoint: http://127.0.0.1:8001/mcp  (Streamable HTTP)
"""

from __future__ import annotations

from datetime import date
from html import escape
from typing import Any

from mcp.server import MCPServer

# ---------------------------------------------------------------------------
# 1. Sample data
# ---------------------------------------------------------------------------

# Fixed "today" so the overdue logic gives the same answer on every run.
AS_OF = date(2026, 12, 1)

BUSINESS_UNITS = ("CX Services", "Digital Engineering", "AI & Analytics", "Corporate Functions")
PROGRAMS = (
    "Customer Experience Excellence",
    "Cloud & Data Foundations",
    "Responsible AI",
    "Information Security Awareness",
)
STATUSES = ("Completed", "In Progress", "Not Started")

CX, DE, AI, CF = BUSINESS_UNITS
CXE, CDF, RAI, ISA = PROGRAMS

# (business_unit, program, status, progress_pct, due_date)
_RAW: list[tuple[str, str, str, int, str]] = [
    (CX, CXE, "Completed", 100, "2026-09-30"),
    (CX, CXE, "Completed", 100, "2026-09-30"),
    (CX, CXE, "In Progress", 60, "2026-12-31"),
    (CX, ISA, "Completed", 100, "2026-10-31"),
    (CX, ISA, "In Progress", 40, "2026-11-15"),
    (CX, RAI, "Not Started", 0, "2027-01-31"),
    (DE, CDF, "Completed", 100, "2026-10-15"),
    (DE, CDF, "In Progress", 75, "2026-12-20"),
    (DE, CDF, "In Progress", 20, "2026-11-01"),
    (DE, ISA, "Completed", 100, "2026-10-31"),
    (DE, ISA, "Completed", 100, "2026-10-31"),
    (DE, RAI, "In Progress", 50, "2027-01-31"),
    (AI, CDF, "Completed", 100, "2026-10-15"),
    (AI, CDF, "Completed", 100, "2026-10-15"),
    (AI, RAI, "Completed", 100, "2026-11-30"),
    (AI, RAI, "In Progress", 85, "2027-01-31"),
    (AI, RAI, "Not Started", 0, "2026-11-20"),
    (AI, ISA, "In Progress", 90, "2026-12-15"),
    (CF, ISA, "Completed", 100, "2026-10-31"),
    (CF, ISA, "Completed", 100, "2026-10-31"),
    (CF, ISA, "Not Started", 0, "2026-11-10"),
    (CF, CXE, "In Progress", 30, "2026-12-31"),
    (CF, RAI, "Not Started", 0, "2027-01-31"),
    (CF, CDF, "Not Started", 0, "2027-01-31"),
]

ENROLMENTS: list[dict[str, Any]] = [
    {
        "enrolment_id": f"E-{i:03d}",
        "business_unit": bu,
        "program": prog,
        "status": status,
        "progress_pct": pct,
        "due_date": due,
        "overdue": status != "Completed" and date.fromisoformat(due) < AS_OF,
    }
    for i, (bu, prog, status, pct, due) in enumerate(_RAW, start=1)
]

METRICS = ("completion_rate_pct", "average_progress_pct", "overdue", "enrolled")

# ---------------------------------------------------------------------------
# 2. Helpers: validation and aggregation
# ---------------------------------------------------------------------------


def _match(value: str, valid: tuple[str, ...], label: str) -> str:
    """Case-insensitive, whitespace-tolerant lookup that returns the canonical name."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string. Valid values: {', '.join(valid)}")
    lookup = {v.lower(): v for v in valid}
    key = value.strip().lower()
    if key not in lookup:
        raise ValueError(f"Unknown {label} '{value.strip()[:60]}'. Valid values: {', '.join(valid)}")
    return lookup[key]


def check_program(program: str) -> str:
    """Validate a training program name and return its canonical spelling."""
    return _match(program, PROGRAMS, "program")


def check_business_unit(business_unit: str) -> str:
    """Validate a business unit name and return its canonical spelling."""
    return _match(business_unit, BUSINESS_UNITS, "business_unit")


def select(program: str | None = None, business_unit: str | None = None) -> list[dict[str, Any]]:
    """Return copies of enrolments, optionally filtered by (validated) program and/or business unit."""
    prog = check_program(program) if program else None
    bu = check_business_unit(business_unit) if business_unit else None
    return [
        dict(e)
        for e in ENROLMENTS
        if (prog is None or e["program"] == prog) and (bu is None or e["business_unit"] == bu)
    ]


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute dashboard KPIs for a list of enrolments (safe for an empty list)."""
    n = len(rows)
    done = sum(1 for r in rows if r["status"] == "Completed")
    return {
        "enrolled": n,
        "completed": done,
        "in_progress": sum(1 for r in rows if r["status"] == "In Progress"),
        "not_started": sum(1 for r in rows if r["status"] == "Not Started"),
        "overdue": sum(1 for r in rows if r["overdue"]),
        "average_progress_pct": round(sum(r["progress_pct"] for r in rows) / n, 1) if n else 0.0,
        "completion_rate_pct": round(100 * done / n, 1) if n else 0.0,
    }


def group_by(rows: list[dict[str, Any]], key: str, order: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    """Summarise rows per value of `key`, in a fixed display order, skipping empty groups."""
    out: dict[str, dict[str, Any]] = {}
    for name in order:
        subset = [r for r in rows if r[key] == name]
        if subset:
            out[name] = summarise(subset)
    return out


# ---------------------------------------------------------------------------
# 3. Server
# ---------------------------------------------------------------------------

mcp = MCPServer(
    name="training-dashboard",
    title="Training Dashboard (sample data)",
    instructions=(
        "Builds training dashboards by program and business unit from synthetic "
        "data. Call list_dimensions first to see valid names. Use the get_* tools "
        "for JSON data and render_dashboard_html for a ready-to-save HTML page."
    ),
)

# ---------------------------------------------------------------------------
# 4. Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def list_dimensions() -> dict[str, Any]:
    """List the valid training programs, business units, statuses and the as-of date.

    Call this first so later tool calls use exact names.
    """
    return {
        "as_of": AS_OF.isoformat(),
        "programs": list(PROGRAMS),
        "business_units": list(BUSINESS_UNITS),
        "statuses": list(STATUSES),
        "note": "Synthetic sample data only.",
    }


@mcp.tool()
def get_overall_dashboard() -> dict[str, Any]:
    """Get the organisation-wide dashboard: headline KPIs, a breakdown by program and a breakdown by business unit."""
    return {
        "as_of": AS_OF.isoformat(),
        "overall": summarise(ENROLMENTS),
        "by_program": group_by(ENROLMENTS, "program", PROGRAMS),
        "by_business_unit": group_by(ENROLMENTS, "business_unit", BUSINESS_UNITS),
    }


@mcp.tool()
def get_program_dashboard(program: str) -> dict[str, Any]:
    """Get the dashboard for one training program, broken down by business unit.

    Args:
        program: Exact program name from list_dimensions (case-insensitive).
    """
    prog = check_program(program)
    rows = select(program=prog)
    return {
        "program": prog,
        "as_of": AS_OF.isoformat(),
        "kpis": summarise(rows),
        "by_business_unit": group_by(rows, "business_unit", BUSINESS_UNITS),
    }


@mcp.tool()
def get_business_unit_dashboard(business_unit: str) -> dict[str, Any]:
    """Get the dashboard for one business unit, broken down by training program.

    Args:
        business_unit: Exact business unit name from list_dimensions (case-insensitive).
    """
    bu = check_business_unit(business_unit)
    rows = select(business_unit=bu)
    return {
        "business_unit": bu,
        "as_of": AS_OF.isoformat(),
        "kpis": summarise(rows),
        "by_program": group_by(rows, "program", PROGRAMS),
    }


@mcp.tool()
def get_program_business_unit_matrix(metric: str = "completion_rate_pct") -> dict[str, Any]:
    """Cross-tab of training programs (rows) against business units (columns).

    Args:
        metric: One of completion_rate_pct, average_progress_pct, overdue or enrolled.

    A null cell means that business unit has no enrolments in that program.
    """
    m = _match(metric, METRICS, "metric")
    matrix: dict[str, dict[str, Any]] = {}
    for prog in PROGRAMS:
        matrix[prog] = {}
        for bu in BUSINESS_UNITS:
            rows = select(program=prog, business_unit=bu)
            matrix[prog][bu] = summarise(rows)[m] if rows else None
    return {"metric": m, "as_of": AS_OF.isoformat(), "matrix": matrix}


@mcp.tool()
def get_overdue_enrolments(program: str | None = None, business_unit: str | None = None) -> dict[str, Any]:
    """List enrolments that are past their due date and not completed.

    Args:
        program: Optional program filter.
        business_unit: Optional business unit filter.
    """
    rows = [r for r in select(program, business_unit) if r["overdue"]]
    rows.sort(key=lambda r: r["due_date"])
    return {"as_of": AS_OF.isoformat(), "count": len(rows), "overdue": rows}


@mcp.tool()
def render_dashboard_html(
    group_by_dimension: str = "business_unit",
    program: str | None = None,
    business_unit: str | None = None,
) -> str:
    """Render a self-contained HTML dashboard page (KPI tiles, progress bars, overdue list).

    Args:
        group_by_dimension: "business_unit" or "program" - what each table row represents.
        program: Optional filter to one program.
        business_unit: Optional filter to one business unit.

    Returns a complete HTML document as text. Save it as a .html file to view it.
    """
    dim = _match(group_by_dimension, ("business_unit", "program"), "group_by_dimension")
    rows = select(program, business_unit)
    order = BUSINESS_UNITS if dim == "business_unit" else PROGRAMS
    groups = group_by(rows, dim, order)
    k = summarise(rows)
    overdue = sorted((r for r in rows if r["overdue"]), key=lambda r: r["due_date"])

    scope = " / ".join(x for x in (check_program(program) if program else None,
                                   check_business_unit(business_unit) if business_unit else None) if x) or "All training"
    heading = "business unit" if dim == "business_unit" else "program"

    tiles = "".join(
        f'<div class="tile"><div class="v">{escape(str(v))}</div><div class="l">{escape(label)}</div></div>'
        for label, v in (
            ("Enrolled", k["enrolled"]),
            ("Completion rate", f'{k["completion_rate_pct"]}%'),
            ("Avg progress", f'{k["average_progress_pct"]}%'),
            ("Overdue", k["overdue"]),
        )
    )
    body = "".join(
        f'<tr><td>{escape(name)}</td><td>{g["enrolled"]}</td><td>{g["completed"]}</td>'
        f'<td>{g["overdue"]}</td><td class="bar"><span style="width:{g["average_progress_pct"]}%"></span></td>'
        f'<td>{g["average_progress_pct"]}%</td></tr>'
        for name, g in groups.items()
    ) or '<tr><td colspan="6">No data for this selection.</td></tr>'
    late = "".join(
        f'<li>{escape(r["enrolment_id"])} &middot; {escape(r["business_unit"])} &middot; {escape(r["program"])} '
        f'&middot; due {escape(r["due_date"])} ({r["progress_pct"]}%)</li>'
        for r in overdue
    ) or "<li>None</li>"

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Training Dashboard</title>
<style>
:root{{--bg:#f5f7fa;--card:#fff;--text:#1d2433;--muted:#667085;--line:#e4e7ec;--brand:#1f5eff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1420;--card:#171e2e;--text:#e6e9f0;--muted:#9aa4b8;--line:#2a3347}}}}
body{{margin:0;padding:16px;background:var(--bg);color:var(--text);font:14px system-ui,sans-serif}}
main{{max-width:900px;margin:auto}} h1{{font-size:20px;margin:0 0 4px}} .sub{{color:var(--muted);margin-bottom:16px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}}
.tile,.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}}
.v{{font-size:24px;font-weight:600}} .l{{color:var(--muted)}}
table{{width:100%;border-collapse:collapse}} th,td{{text-align:left;padding:8px;border-bottom:1px solid var(--line)}}
.bar{{width:30%}} .bar span{{display:block;height:8px;background:var(--brand);border-radius:99px}}
.card{{overflow-x:auto;margin-bottom:16px}} ul{{margin:8px 0 0;padding-left:18px}}
</style></head><body><main>
<h1>Training dashboard by {heading}</h1>
<div class="sub">{escape(scope)} &middot; as of {AS_OF.isoformat()} &middot; sample data</div>
<div class="tiles">{tiles}</div>
<div class="card"><table><thead><tr><th>{escape(heading.title())}</th><th>Enrolled</th><th>Completed</th><th>Overdue</th><th>Progress</th><th></th></tr></thead>
<tbody>{body}</tbody></table></div>
<div class="card"><strong>Overdue enrolments</strong><ul>{late}</ul></div>
</main></body></html>"""


# ---------------------------------------------------------------------------
# 5. Resources - read-only content a client can load as context
# ---------------------------------------------------------------------------


@mcp.resource("training://dashboard/{dimension}", mime_type="text/html")
def dashboard_page(dimension: str) -> str:
    """The full training dashboard as an HTML page, grouped by 'business_unit' or 'program'.

    The {dimension} part of the URI is passed in as the function argument and
    validated by render_dashboard_html. Examples:
    training://dashboard/business_unit and training://dashboard/program
    """
    return render_dashboard_html(group_by_dimension=dimension)


# ---------------------------------------------------------------------------
# 6. Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8001, streamable_http_path="/mcp")
