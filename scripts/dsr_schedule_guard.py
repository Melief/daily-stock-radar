#!/usr/bin/env python3
"""Schedule and upstream-success guard for DSR and the VYUS refresh."""
from __future__ import annotations

import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo


FINVIZ_REFRESH_WORKFLOW = "Refresh Finviz tickers and sync to Google Sheets"

def should_run(
    event_name: str,
    schedule: str,
    offset: str,
    upstream_conclusion: str = "",
    upstream_workflow: str = "",
) -> bool:
    if event_name == "workflow_run":
        return (
            upstream_workflow == FINVIZ_REFRESH_WORKFLOW
            and upstream_conclusion == "success"
        )
    if event_name == "workflow_dispatch":
        return True
    return False


def main() -> int:
    event_name = os.getenv("GITHUB_EVENT_NAME", "")
    schedule = os.getenv("SCHEDULE", "")
    upstream_conclusion = os.getenv("UPSTREAM_CONCLUSION", "")
    upstream_workflow = os.getenv("UPSTREAM_WORKFLOW_NAME", "")
    offset = datetime.now(ZoneInfo("Europe/Amsterdam")).strftime("%z")
    run = should_run(
        event_name, schedule, offset, upstream_conclusion, upstream_workflow
    )
    print(f"run={'true' if run else 'false'}")
    if event_name == "workflow_run" and not run:
        detail = (
            f"upstream workflow={upstream_workflow or 'UNKNOWN'}; "
            f"conclusion={upstream_conclusion or 'UNKNOWN'}"
        )
    else:
        detail = f"{schedule or event_name}; Amsterdam UTC{offset}"
    print(
        f"DSR schedule guard: {detail}; "
        f"{'running' if run else 'skipping'}.",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
