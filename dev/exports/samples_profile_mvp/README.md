# Scene Profile MVP — English PNG exports

These 22 PNGs were rendered at 2× resolution from the executed notebook
[`../../samples_profile_mvp_exploration.ipynb`](../../samples_profile_mvp_exploration.ipynb).
The interactive originals remain in the notebook. The same PNGs are embedded on
[Samples - Scene Profile MVP](https://app.notion.com/p/419789bf88f98082b9dfe24fc72f596f).

Source dataset: `samples/samples_profile_mvp` (47 training and 12 test samples).
The 1,489 drawable object occurrences comprise 1,079 selected and 410 excluded
occurrences; these are not necessarily independent real objects or events.
No LLM inference or semantic filter scoring was performed. Text token counts
exclude chat-wrapper, special and image tokens.

| PNG | Note |
| --- | --- |
| [Object counts by scene](object_counts.png) | Selected and excluded current object occurrences. These counts describe drawable objects at the decision time, not all raw detections. |
| [Relevant-object count distribution](object_count_distribution.png) | Every sample is shown. More selected objects increase the potential input size but do not by themselves indicate lower data quality. |
| [Object filtering rate](filter_fraction.png) | The excluded fraction measures geometric selection reduction, not semantic filter accuracy or token savings. |
| [Filtering by distance and zone](zone_filter_heatmap.png) | Mutually exclusive combinations of the overlapping sector and nearby circle. The nearby selection rule also depends on object class. |
| [Support for the zone statistics](zone_counts_heatmap.png) | Counts behind the filtering heatmap. Sparse cells should not be treated as reliable performance estimates. |
| [Distance distributions](distance_ecdf.png) | Compare selected and excluded object-centre distances. Distances are XY reference-point distances, not bumper gaps. |
| [Object positions relative to the ego vehicle](ego_positions.png) | The sector and nearby-circle outlines use the recorded configuration. Objects outside these zones may still be selected for other recorded reasons. |
| [Selected-object class coverage](class_coverage.png) | Class proportions are normalized within each split. Full class attributes of excluded objects are not available in the saved JSON. |
| [Recorded selection reasons](relevance_reasons.png) | Reasons overlap and may sum to more than 100%. They are rule-based evidence, not human relevance or stop-cause labels. |
| [Common selection-reason combinations](reason_combinations.png) | These combinations show which rules jointly retain objects; they do not establish causal importance. |
| [Interaction features](interaction_complexity.png) | Moving-object and corridor-overlap counts are descriptive proxies. The 0.5 m/s threshold is exploratory; overlap does not prove a stop cause. |
| [Missing decision information by scene](missingness_per_scene.png) | Unknown lane, route, signal and conflict information constrains which decisions are supported by the saved input. |
| [Missing-information summary](missingness_summary.png) | All 15 inspected decision fields are unknown throughout this export. Object-field fractions are averaged with equal sample weight. |
| [Front-camera frame age](camera_age.png) | Frame age uses the image source timestamp. Low age alone does not prove full sensor synchronization. |
| [Channel freshness](channel_age.png) | Channel age uses message receipt time and must be interpreted separately from camera source-time age. |
| [Channel freshness by scene](channel_age_matrix.png) | The matrix highlights stale or absent channels. A recent receipt does not guarantee a recent sensor measurement. |
| [Relevant-object count versus prompt size](object_count_vs_prompt.png) | Four real prompt templates are rendered without model inference. Token counts cover text content only, excluding chat-wrapper and image tokens. |
| [Prompt size by template and split](prompt_template_sizes.png) | Template comparisons use the same saved samples. Input length alone cannot establish total inference time or answer quality. |
| [Paired prompt-size reduction](paired_prompt_reduction.png) | With the local Qwen tokenizer, compact_facts uses about 13.7% fewer text-content tokens at the median than full_json. This is not a measured latency improvement. |
| [Scene-name coverage across splits](scene_name_coverage.png) | Prefixes are naming groups, not verified independent events. All samples have the stopped_vehicle trigger, which is not a stop-cause label. |
| [Cross-split visual similarity](cross_split_image_similarity.png) | A low dHash distance identifies candidates for manual inspection. It does not prove shared events or train–test leakage. |
| [Front-camera examples from dense scenes](camera_examples.png) | The densest selected-object scene in each split supports manual inspection. Individual actor visibility and occlusion still need annotation. |
