"""Write plain log files and optionally colour action codes in terminal output."""

from copy import copy
import logging
from pathlib import Path
import re


class ActionCodeFormatter(logging.Formatter):
    """Colour action=<predicted_action_code> when ground_truth_action_code exists."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a copy so terminal colours never leak into other handlers."""
        predicted = getattr(record, "predicted_action_code", None)
        expected = getattr(record, "ground_truth_action_code", None)
        if not predicted or not expected:
            return super().format(record)

        colour = "\033[32m" if predicted == expected else "\033[31m"
        terminal_record = copy(record)
        terminal_record.msg = re.sub(
            rf"(\baction=)({re.escape(str(predicted))})(?!\w)",
            lambda match: f"{match.group(1)}{colour}{match.group(2)}\033[0m",
            record.getMessage(),
        )
        terminal_record.args = ()
        return super().format(terminal_record)


class Logger:
    def __init__(
        self,
        name: str,
        file: str,
        path: str | Path,
    ):
        try:
            self.path = Path(path).expanduser().resolve()

            self.path.mkdir(
                parents=True,
                exist_ok=True,
            )

        except (TypeError, ValueError, OSError) as error:
            raise RuntimeError(
                f"Log folder could not be created: {path}. "
                f"Reason: {error}"
            ) from error

        self.file = (
            file
            if file.endswith(".log")
            else f"{file}.log"
        )
        
        self.file_path = self.path / self.file

        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        # Doppelte Handler in Jupyter verhindern
        for handler in list(self.logger.handlers):
            handler.close()
            self.logger.removeHandler(handler)

        log_format = "%(asctime)s | %(levelname)s | %(message)s"
        formatter = logging.Formatter(log_format)

        try:
            file_handler = logging.FileHandler(
                self.file_path,
                encoding="utf-8",
            )

        except OSError as error:
            raise RuntimeError(
                f"Log file could not be created: {self.file_path}. "
                f"Reason: {error}"
            ) from error

        file_handler.setFormatter(formatter)

        terminal_handler = logging.StreamHandler()
        terminal_handler.setFormatter(ActionCodeFormatter(log_format))

        self.logger.addHandler(file_handler)
        self.logger.addHandler(terminal_handler)

    def info(
        self,
        message: str,
        *,
        predicted_action_code: str | None = None,
        ground_truth_action_code: str | None = None,
    ) -> None:
        """Log a message, colouring its predicted code when a reference is supplied.

        Args: message is the existing log text with an action=<code> field;
            optional action codes determine terminal colour (green for a match,
            red otherwise). Missing codes preserve plain output. The file always
            receives the original text.
        Returns: None.
        """
        self.logger.info(
            message,
            extra={
                "predicted_action_code": predicted_action_code,
                "ground_truth_action_code": ground_truth_action_code,
            },
        )

    def warning(self, message: str):
        self.logger.warning(message)

    def error(self, message: str):
        self.logger.error(message)

    def exception(self, message: str):
        self.logger.exception(message)
