# Scene2.1 prompt previews for v2

The Scene Pipeline replayed the same recorded instant for all three previews
(`1781682474680247877` ns). Each request uses the same front image and action
rules. The samples also contain the four side camera images. This run prepared
requests only, so it provides input examples and text sizes.

| Prompt | Scene profile | Selected objects | History | Qwen3.5-9B text tokens, v1 → v2 | Gemma 4 12B text tokens, v1 → v2 |
|---|---|---:|---|---:|---:|
| [Compact history](compact_history/prompt.txt) | `profile_02` | 3 of 4 | 4.4 s and 2.4 s ago | 1,122 → 836 | 1,176 → 841 |
| [Balanced objects](balanced_objects/prompt.txt) | `profile_balanced_context` | 4 of 4 | omitted | 1,058 → 706 | 1,112 → 708 |
| [Structured history](structured_history/prompt.txt) | `profile_balanced_context` | 4 of 4 | 4.4 s and 2.4 s ago | 1,293 → 921 | 1,360 → 926 |

Both balanced previews add a pedestrian 3.02 m ahead and 3.8 m to the right.
Object IDs are local to each sample. The compact preview's `O3` car is `O4` in
the balanced previews, where `O3` identifies the pedestrian. Historical rows use
the current alias of the same track. The times are ages of recorded scene snapshots.

In v2, `HALT` applies when the situation requires ego to stop or remain
stationary. `ABSTAIN` applies if the evidence prevents a supported choice. Each
`response_schema.json` binds object references to the objects in that prompt.
The counts use local tokenizers on the prompt text alone, excluding the image,
chat template and special tokens. The comparison uses the corresponding examples
from the same instant. [v1 preview set](../context_scene2_1_20261128/README.md#later-point-that-demonstrates-the-changed-selection), [v2 action set](../../actions/context_maneuvers_v2.yaml)

## Reproduce

Run from the repository root in the project environment.

```bash
python runs/scene_run_compact_history.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
python runs/scene_run_balanced_objects.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
python runs/scene_run_structured_history.py --prompt-version 2 --timestamp-ns 1781682474680247877 --no-plots
```

The local outputs for the `HALT` previews include images, sample data and
provenance under `samples/prompt_previews/context_scene2_1_20261129_v2_halt_rule/`.
