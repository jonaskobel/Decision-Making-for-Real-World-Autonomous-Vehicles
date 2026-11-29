"""Preview scene2.1 with the existing selection and a compact history prompt."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from runs.scene_prompt_preview import main as preview


def main(argv=None):
    """Export the compact-history example; no model is loaded."""
    return preview("compact_history", argv)


if __name__ == "__main__":
    main()
