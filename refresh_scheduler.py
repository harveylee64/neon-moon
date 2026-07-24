"""Manage named Tkinter refresh jobs without creating duplicate timers."""

from __future__ import annotations

from collections.abc import Callable
from tkinter import Misc


class RefreshScheduler:
    """Schedule and cancel named Tkinter ``after`` callbacks."""

    def __init__(self, widget: Misc) -> None:
        """Store the Tkinter widget that owns scheduled callbacks."""
        self.widget = widget
        self.scheduled_jobs: dict[str, str] = {}

    def schedule(
        self,
        job_name: str,
        delay_milliseconds: int,
        callback: Callable[[], None],
    ) -> None:
        """Replace any existing job with one newly scheduled callback."""
        self.cancel(job_name)

        job_identifier = self.widget.after(
            delay_milliseconds,
            self._run_job,
            job_name,
            callback,
        )
        self.scheduled_jobs[job_name] = job_identifier

    def _run_job(
        self,
        job_name: str,
        callback: Callable[[], None],
    ) -> None:
        """Remove a completed timer from tracking before running it."""
        self.scheduled_jobs.pop(job_name, None)
        callback()

    def cancel(self, job_name: str) -> None:
        """Cancel one named job when it exists."""
        job_identifier = self.scheduled_jobs.pop(
            job_name,
            None,
        )

        if job_identifier is None:
            return

        try:
            self.widget.after_cancel(job_identifier)
        except Exception:
            # A job may already have fired while cancellation was requested.
            pass

    def cancel_all(self) -> None:
        """Cancel every tracked refresh job."""
        for job_name in list(self.scheduled_jobs):
            self.cancel(job_name)
