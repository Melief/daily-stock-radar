"""Tests for the Finviz-dependent DSR workflow guard."""
import unittest

from scripts.dsr_schedule_guard import FINVIZ_REFRESH_WORKFLOW, should_run


class DsrScheduleGuardTests(unittest.TestCase):
    def test_dsr_runs_after_successful_finviz_refresh(self):
        self.assertTrue(
            should_run(
                "workflow_run",
                "",
                "+0100",
                "success",
                FINVIZ_REFRESH_WORKFLOW,
            )
        )

    def test_dsr_does_not_run_after_failed_finviz_refresh(self):
        for conclusion in ("failure", "cancelled", "skipped", ""):
            with self.subTest(conclusion=conclusion):
                self.assertFalse(
                    should_run(
                        "workflow_run",
                        "",
                        "+0100",
                        conclusion,
                        FINVIZ_REFRESH_WORKFLOW,
                    )
                )

    def test_other_workflows_cannot_start_dsr(self):
        for workflow in (
            "Update TradingView screener tickers",
            "Manual sync Finviz tickers to Google Sheets",
            "",
        ):
            with self.subTest(workflow=workflow):
                self.assertFalse(
                    should_run("workflow_run", "", "+0100", "success", workflow)
                )

    def test_schedule_events_cannot_start_dsr(self):
        for cron, offset in (
            ("0 14-21 * * 1-5", "+0100"),
            ("0 14-21 * * 1-5", "+0200"),
            ("0 2 * * 1-5", "+0200"),
            ("0 3 * * 1-5", "+0100"),
            ("45 1 * * 1-5", "+0200"),
            ("45 2 * * 1-5", "+0100"),
        ):
            with self.subTest(cron=cron, offset=offset):
                self.assertFalse(should_run("schedule", cron, offset))

    def test_manual_and_push_events_cannot_start_dsr(self):
        self.assertFalse(should_run("workflow_dispatch", "", "+0200"))
        self.assertFalse(should_run("push", "", "+0100"))


if __name__ == "__main__":
    unittest.main()
