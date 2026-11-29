# Readable scene prompt

The new `readable_scene_v1` template converts SampleData into the approved
line-oriented English format. It is paired with `readable_advisor_v1` and
`readable_actions_v1`; output remains one JSON action from exactly five choices.

- [Complete prompt](prompt.txt): SYSTEM, EGO, OBJECTS, TRAFFIC SIGNAL, ACTIONS and OUTPUT.
- [Rendered scene facts](sample_data.txt).
- [Response schema](response_schema.json), validated without sending schema text.
- [Preview source, hashes, aliases and token counts](preview.json).
- [Experiment config](../../configs/readable_actions_v1.yaml).
- [System prompt](../../system_prompts/readable_advisor_v1.md).
- [Action set](../../actions/readable_actions_v1.yaml).

Source: training `scene2.1/sample_37fbd455b0f1f905` in export
`20261115T111139_972456Z_485f69f4`. All four selected objects retain their IDs,
classes, spatial directions, speeds, duration bounds and upstream relevance
reasons. An unknown class remains unknown. The front image is included by the
config; its hash is recorded in the preview. No image-based labels are added.

Spatial selection reasons are shown as `ego relation:`, including `nearby`
where supplied. Trigger objects additionally state `This object triggered the
sample.` on a separate line; this refers to sample generation, not inference.

Objects get one block each, without a fixed count. Available route/left-lane
facts appear as additional sections, using yes/no for known booleans. Null
optional fields are omitted; known zero and false values remain. An unavailable
ego signal state is explicitly unknown. Planner references never set a signal
color or measured stop-line distance.

Object motion uses `total speed:` for the speed magnitude and `velocity along
ego heading:` for its signed ground-velocity component along ego's forward
axis. The latter is not a velocity relative to the moving ego.

Displayed measurements use one decimal, with finer resolution for very small
nonzero values so position/velocity signs remain. Positive duration lower bounds
use conservative truncation to two decimals, or finer for tiny durations, and
the words `at least`. Source SampleData retains its exact values. Raw schema
versions, timestamps, ROS topics and planner world pose are omitted.

Training-only formatting checks passed on all 47 samples and 859 selected
objects, preserving IDs and source data. This example is 634 Qwen text tokens
and 638 Gemma text tokens, counted with cached tokenizer files and special
tokens disabled. Counts exclude image tokens and chat wrappers. No model run
or runtime/accuracy measurement was performed for this variant.

Inspect a prompt without loading models or writing into source samples:

```python
from llm_pipeline.config import load_config
from llm_pipeline.prompting.builder import PromptBuilder
from llm_pipeline.sample_loader import SampleLoader

experiment = load_config("experiments/configs/readable_actions_v1.yaml")
sample = SampleLoader().load(
    "samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/"
    "scene2.1/sample_37fbd455b0f1f905"
)
prompt = PromptBuilder(experiment.resources).build(sample, experiment.variants[0])
print(prompt.text)
```

The optional model-run command, from the repository root, still selects only
this single sample:

```bash
python runs/run_001.py \
  --sample samples/samples_profile_mvp/training/20261115T111139_972456Z_485f69f4/scene2.1/sample_37fbd455b0f1f905 \
  --models readable_actions_v1 \
  --n-runs 5
```

The config has two existing models, one prompt variant, max_tokens=64,
temperature=0.2 and thinking disabled. The command above was not executed.
Old annotations remain unchanged and belong to their original action sets;
new references identify `readable_actions_v1`.
