"""Training Progress Tracker - sample MCP server.

Exposes SYNTHETIC training data (six fictional learners across the DIS, DES and
Practice departments) through the Model Context Protocol. It is self-contained:
it reads no files, calls no APIs and connects to no real employee records.

Run:    python server.py
Endpoint: http://localhost:8000/mcp  (Streamable HTTP)
"""

from __future__ import annotations

import json
from typing import Any

from mcp.server import MCPServer

# ---------------------------------------------------------------------------
# 1. Sample data (fictional - for learning purposes only)
# ---------------------------------------------------------------------------

DEPARTMENTS = ("DIS", "DES", "Practice")

CERT_CERTIFIED = "Certified"
CERT_IN_PROGRESS = "In Progress"
CERT_NOT_STARTED = "Not Started"

COURSE_CATALOGUE: list[dict[str, Any]] = [
    {"course": "Cloud Fundamentals", "department": "DIS", "duration_hours": 12, "certification": "Cloud Practitioner"},
    {"course": "Data Engineering Essentials", "department": "DIS", "duration_hours": 20, "certification": "Data Engineer Associate"},
    {"course": "Secure Coding", "department": "DES", "duration_hours": 8, "certification": "Secure Developer"},
    {"course": "Test Automation", "department": "DES", "duration_hours": 16, "certification": "Automation Specialist"},
    {"course": "Client Engagement", "department": "Practice", "duration_hours": 6, "certification": "Engagement Lead"},
    {"course": "Project Governance", "department": "Practice", "duration_hours": 10, "certification": "Governance Foundation"},
]

LEARNERS: list[dict[str, Any]] = [
    {"id": "L001", "name": "Asha Verma", "department": "DIS", "course": "Cloud Fundamentals", "progress_pct": 100, "certification_status": CERT_CERTIFIED},
    {"id": "L002", "name": "Ben Carter", "department": "DIS", "course": "Data Engineering Essentials", "progress_pct": 65, "certification_status": CERT_IN_PROGRESS},
    {"id": "L003", "name": "Chitra Rao", "department": "DES", "course": "Secure Coding", "progress_pct": 100, "certification_status": CERT_CERTIFIED},
    {"id": "L004", "name": "Daniel Okoye", "department": "DES", "course": "Test Automation", "progress_pct": 30, "certification_status": CERT_IN_PROGRESS},
    {"id": "L005", "name": "Elena Petrova", "department": "Practice", "course": "Client Engagement", "progress_pct": 80, "certification_status": CERT_IN_PROGRESS},
    {"id": "L006", "name": "Farid Khan", "department": "Practice", "course": "Project Governance", "progress_pct": 0, "certification_status": CERT_NOT_STARTED},
]

# ---------------------------------------------------------------------------
# 2. Helpers: validation and aggregation
# ---------------------------------------------------------------------------


def normalise_department(department: str) -> str:
    """Validate a department name and return its canonical spelling.

    Matching is case-insensitive and ignores surrounding whitespace, so
    " dis " and "DIS" are equivalent. Raises ValueError (which the SDK reports
    to the client as a tool error) for anything that is not DIS, DES or Practice.
    """
    if not isinstance(department, str) or not department.strip():
        raise ValueError(f"department must be a non-empty string. Valid values: {', '.join(DEPARTMENTS)}")
    lookup = {d.lower(): d for d in DEPARTMENTS}
    key = department.strip().lower()
    if key not in lookup:
        raise ValueError(f"Unknown department '{department.strip()[:50]}'. Valid values: {', '.join(DEPARTMENTS)}")
    return lookup[key]


def learners_in(department: str) -> list[dict[str, Any]]:
    """Return copies of the learner records for one (already validated) department."""
    return [dict(learner) for learner in LEARNERS if learner["department"] == department]


def summarise(learners: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute headline metrics for a list of learners (safe for an empty list)."""
    total = len(learners)
    certified = sum(1 for lr in learners if lr["certification_status"] == CERT_CERTIFIED)
    average = round(sum(lr["progress_pct"] for lr in learners) / total, 1) if total else 0.0
    return {
        "learners": total,
        "average_progress_pct": average,
        "certified": certified,
        "in_progress": sum(1 for lr in learners if lr["certification_status"] == CERT_IN_PROGRESS),
        "not_started": sum(1 for lr in learners if lr["certification_status"] == CERT_NOT_STARTED),
        "certification_rate_pct": round(100 * certified / total, 1) if total else 0.0,
    }


# ---------------------------------------------------------------------------
# 3. Server instance
# ---------------------------------------------------------------------------

mcp = MCPServer(
    name="training-progress-tracker",
    title="Training Progress Tracker (sample data)",
    instructions=(
        "Provides synthetic training progress data for the DIS, DES and Practice "
        "departments. Use the tools for numbers, the resources for reference "
        "data, and the generate_training_report prompt for report structure."
    ),
)

# ---------------------------------------------------------------------------
# 4. Tools - actions the model can call
# ---------------------------------------------------------------------------


@mcp.tool()
def get_training_summary() -> dict[str, Any]:
    """Get an organisation-wide training summary.

    Returns overall metrics (learner count, average progress, certification
    counts and rate) plus the same metrics broken down by department.
    Uses sample data only.
    """
    return {
        "overall": summarise(LEARNERS),
        "by_department": {d: summarise(learners_in(d)) for d in DEPARTMENTS},
    }


@mcp.tool()
def get_department_progress(department: str) -> dict[str, Any]:
    """Get training progress for one department.

    Args:
        department: One of DIS, DES or Practice (case-insensitive).

    Returns the department's headline metrics and a per-course progress list.
    """
    dept = normalise_department(department)
    members = learners_in(dept)
    return {
        "department": dept,
        "metrics": summarise(members),
        "courses": [
            {"course": m["course"], "progress_pct": m["progress_pct"], "certification_status": m["certification_status"]}
            for m in members
        ],
    }


@mcp.tool()
def search_learners(department: str) -> dict[str, Any]:
    """List the learners in a department, with course, progress and certification status.

    Args:
        department: One of DIS, DES or Practice (case-insensitive).
    """
    dept = normalise_department(department)
    members = learners_in(dept)
    return {"department": dept, "count": len(members), "learners": members}


# ---------------------------------------------------------------------------
# 5. Resources - read-only data the client can load as context
# ---------------------------------------------------------------------------


@mcp.resource("training://catalogue", mime_type="application/json")
def course_catalogue() -> str:
    """The full course catalogue (course, owning department, duration, certification)."""
    return json.dumps({"courses": COURSE_CATALOGUE}, indent=2)


@mcp.resource("training://departments/{department}/learners", mime_type="application/json")
def department_learners(department: str) -> str:
    """Learner information for one department (DIS, DES or Practice).

    The {department} part of the URI is passed in as the function argument.
    """
    dept = normalise_department(department)
    return json.dumps({"department": dept, "learners": learners_in(dept)}, indent=2)


# ---------------------------------------------------------------------------
# 6. Prompt - a reusable instruction template
# ---------------------------------------------------------------------------


@mcp.prompt()
def generate_training_report(department: str) -> str:
    """Create instructions for a department-wise training progress report.

    Args:
        department: One of DIS, DES or Practice (case-insensitive).
    """
    dept = normalise_department(department)
    return (
        f"You are preparing a training progress report for the {dept} department.\n\n"
        "Steps:\n"
        f"1. Call get_department_progress with department='{dept}' for headline metrics.\n"
        f"2. Call search_learners with department='{dept}' for learner-level detail.\n"
        "3. Read training://catalogue to confirm course names and certifications.\n\n"
        "Report structure:\n"
        "- Executive summary: average progress and certification rate, in two sentences.\n"
        "- Progress by course: a table of course, learner, progress % and status.\n"
        "- Risks: learners with 0% progress or progress below 50%.\n"
        "- Recommended actions: up to three, each tied to a finding.\n\n"
        "Use only the data returned by the tools. This is sample data, so label the "
        "report 'Illustrative - sample data'. Do not invent figures."
    )


# ---------------------------------------------------------------------------
# 7. Entry point - Streamable HTTP on localhost:8000/mcp
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="127.0.0.1", port=8000, streamable_http_path="/mcp")
