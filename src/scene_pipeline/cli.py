"""Shared command-line options for scene runners."""

import argparse

from .io.timestamps import parse_manual_timestamp


class TimestampAction(argparse.Action):
    """Accept quoted timestamps or separate date, time and AM/PM tokens."""

    def __call__(self, parser, namespace, values, option_string=None) -> None:
        """Parse timestamp tokens into ns or report a command-line error.

        Args: parser/namespace belong to argparse; values are timestamp tokens.
            option_string is the spelling used by the caller.
        Returns: None; sets the destination on namespace.
        """
        try:
            timestamp = parse_manual_timestamp(" ".join(values))
        except ValueError as error:
            raise argparse.ArgumentError(self, str(error)) from error
        setattr(namespace, self.dest, timestamp)


def add_timestamp_argument(parser: argparse.ArgumentParser) -> None:
    """Register the manual time option, including its original misspelling.

    Args: parser is the scene runner's argument parser.
    Returns: None; the parsed namespace gains timestamp (integer ns or None).
    """
    parser.add_argument(
        "--timestamp", "--timstamp", dest="timestamp", nargs="+",
        action=TimestampAction, metavar="TIME",
        help='Export one sample at TIME instead of automatic triggers, e.g. '
        '"2026-06-17 10:07:07.291 AM". Without UTC offset: Europe/Berlin.',
    )
