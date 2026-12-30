"""Verify action colours and preservation of ordinary logs and file contents."""

from contextlib import redirect_stderr
from io import StringIO
import logging
from tempfile import TemporaryDirectory
import unittest

from logging.logger import ActionCodeFormatter, Logger


class LoggerTests(unittest.TestCase):
    """Exercise real handlers without models or external data."""

    def test_action_colours_and_plain_file(self):
        """Only terminal codes get coloured; absent references keep plain text."""
        for expected, colour in (
            ("WAIT", "\033[32m"),
            ("STOP", "\033[31m"),
            (None, ""),
            ("", ""),
        ):
            with self.subTest(expected=expected), TemporaryDirectory() as directory:
                terminal = StringIO()
                with redirect_stderr(terminal):
                    logger = Logger("test_action_colours", "test", directory)
                    try:
                        logger.info(
                            "model=test action=WAIT status=ok",
                            predicted_action_code="WAIT",
                            ground_truth_action_code=expected,
                        )
                        logger.info("ordinary message")
                        logger.warning("ordinary warning")
                        logger.error("ordinary error")
                        saved = logger.file_path.read_text(encoding="utf-8")
                    finally:
                        for handler in list(logger.logger.handlers):
                            handler.close()
                            logger.logger.removeHandler(handler)
                code = f"{colour}WAIT\033[0m" if colour else "WAIT"
                self.assertIn(
                    f"model=test action={code} status=ok", terminal.getvalue()
                )
                self.assertIn("ordinary message", terminal.getvalue())
                self.assertIn("ordinary warning", terminal.getvalue())
                self.assertIn("ordinary error", terminal.getvalue())
                self.assertIn("model=test action=WAIT status=ok", saved)
                self.assertNotIn("\033[", saved)
                if not colour:
                    self.assertNotIn("\033[", terminal.getvalue())

    def test_standard_logging_arguments_and_record_isolation(self):
        """Repeated-run records retain interpolation and stay plain for file handlers."""
        record = logging.makeLogRecord(
            {
                "msg": "sample=WAIT previous_action=WAIT action=%s duration=%.3f s",
                "args": ("WAIT", 0.125),
                "predicted_action_code": "WAIT",
                "ground_truth_action_code": "WAIT",
            }
        )
        self.assertEqual(
            ActionCodeFormatter("%(message)s").format(record),
            "sample=WAIT previous_action=WAIT action=\033[32mWAIT\033[0m duration=0.125 s",
        )
        self.assertEqual(
            logging.Formatter("%(message)s").format(record),
            "sample=WAIT previous_action=WAIT action=WAIT duration=0.125 s",
        )

    def test_legacy_record_is_unchanged(self):
        """Existing logging calls need no metadata and preserve their exact format."""
        record = logging.makeLogRecord({"msg": "action=%s", "args": ("WAIT",)})
        self.assertEqual(
            ActionCodeFormatter("%(message)s").format(record), "action=WAIT"
        )
