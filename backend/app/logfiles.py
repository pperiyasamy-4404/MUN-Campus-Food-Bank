"""Log files that can never fill the disk: errors.log (main.py) and jobs.log (jobs.py)."""

from logging.handlers import RotatingFileHandler


class ErrorLogFile(RotatingFileHandler):
    """A log file that starts a new one at its size, and never drops a line.

    With several server processes, Windows can't rename the file while another
    process has it open. The standard handler then printed "Logging error" and
    lost the line (found by the load test, 13 Nov). This one keeps writing to the
    current file instead, and starts a new one when it can.
    """

    def doRollover(self) -> None:
        try:
            super().doRollover()
        except PermissionError:
            if self.stream is None:
                self.stream = self._open()
