import logging 
from pathlib import Path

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

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )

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
        terminal_handler.setFormatter(formatter)

        self.logger.addHandler(file_handler)
        self.logger.addHandler(terminal_handler)

    def info(self, message: str):
        self.logger.info(message)

    def warning(self, message: str):
        self.logger.warning(message)

    def error(self, message: str):
        self.logger.error(message)

    def exception(self, message: str):
        self.logger.exception(message)