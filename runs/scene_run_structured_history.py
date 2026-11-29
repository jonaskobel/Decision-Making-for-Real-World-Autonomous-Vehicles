"""Preview scene2.1 with balanced selection and a structured history prompt."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runs.scene_prompt_preview import main as preview


def main(argv=None):
    """Export the combined structured-history example; no model is loaded."""
    return preview("structured_history", argv)


if __name__ == "__main__":
    main()
