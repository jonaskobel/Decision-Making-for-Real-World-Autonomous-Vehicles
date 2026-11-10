"""Follow-up replay for every model and prompt variant in the experiment config."""

from contextlib import closing
from dataclasses import replace
from pathlib import Path
import logging
from time import perf_counter

from scene_pipeline import ScenePipeline, SampleWriter
from .pipeline import LLMPipeline, new_run_id
from .inference.runner import generate_one
from .review import ReviewExporter
from .validation import compare_output, load_ground_truth
from .writer import write_json

LOGGER = logging.getLogger('vehicle_runs')


def run_monitored_scene(source, scene_config, experiment, output, *, plots=True,
                        scenes_file=None, runner=None):
    """Run all baseline models sequentially, each with independent variant branches.

    Each model loads once, completes one variant's entire follow-up replay before
    starting the next variant, and unloads before the next model is loaded.
    The baseline alone defines model/variant selection and iteration order.
    Returns: output root containing model/variant subdirectories and summaries.
    """
    cfg = scene_config.followup
    if not cfg.enabled:
        raise ValueError('Monitoring requires followup.enabled=true')
    if not experiment.models:
        raise ValueError('Follow-up requires models in the experiment configuration')
    llm = LLMPipeline(experiment, runner=runner)
    configured = set(cfg.continue_actions) | set(cfg.stop_actions)
    for variant in experiment.variants:
        if variant.include_image and not scene_config.require_camera:
            raise ValueError('Image-based follow-up requires require_camera=true')
        vocabulary = set(llm.builder.actions.load(variant.action_set).document[
            'response_schema']['properties']['recommendation']['enum'])
        if configured != vocabulary:
            raise ValueError('Follow-up action sets must partition the vocabulary for ' + variant.id)
    for model in experiment.models:
        if model.id not in llm.runner.factories:
            raise ValueError('Unknown follow-up model: ' + model.id)
    output = Path(output).resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('Monitoring requires a new or empty output directory: ' + str(output))
    output.mkdir(parents=True, exist_ok=True)
    summary = {'status': 'running', 'models': [],
               'variants': [variant.id for variant in experiment.variants]}
    try:
        for model in experiment.models:
            summary['models'].append(_run_model(
                source, scene_config, experiment, model, output / model.id,
                plots=plots, scenes_file=scenes_file, llm=llm))
        summary['status'] = 'finished_with_errors' if any(
            m['status'] != 'finished' or m['failed_requests'] for m in summary['models']) else 'finished'
    except BaseException as error:
        summary['status'] = 'interrupted' if isinstance(error, KeyboardInterrupt) else 'failed'
        summary['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        write_json(output / 'monitoring.json', summary)
    return output


def _run_model(source, scene_config, experiment, model, output, *, plots, scenes_file, llm):
    """Load once, finish each baseline variant in order, then release model weights."""
    lifecycle = {'model_id': model.id, 'variant_ids': [v.id for v in experiment.variants],
                 'variants': [], 'requests': 0, 'failed_requests': 0}
    session = None
    started = perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    try:
        try:
            session = llm.runner.factories[model.id](model)
            session.load()
        except Exception as error:
            lifecycle['status'] = 'failed'
            lifecycle['error'] = f'{type(error).__name__}: {error}'
            return lifecycle
        lifecycle['load_s'] = perf_counter() - started
        for variant in experiment.variants:
            report = _run_variant(source, scene_config, experiment, model, variant,
                                  output / variant.id, session=session, llm=llm,
                                  plots=plots, scenes_file=scenes_file)
            lifecycle['variants'].append(report)
            lifecycle['requests'] += report['requests']
            lifecycle['failed_requests'] += report['failed_requests']
    except BaseException as error:
        lifecycle['status'] = 'interrupted' if isinstance(error, KeyboardInterrupt) else 'failed'
        lifecycle['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        try:
            if session is not None:
                session.unload()
        finally:
            lifecycle.setdefault('status', 'finished')
            for key in ('closed_sequences', 'closed_branches', 'unresolved_sequences'):
                lifecycle[key] = sum(report[key] for report in lifecycle['variants'])
            lifecycle['elapsed_s'] = perf_counter() - started
            write_json(output / 'monitoring.json', lifecycle)
    return lifecycle


def _run_variant(source, scene_config, experiment, model, variant, output, *,
                 session, llm, plots, scenes_file):
    """Complete one independent template replay using the already loaded model."""
    writer = SampleWriter(output)
    run_id = new_run_id()
    selected = replace(experiment, models=(model,), variants=(variant,))
    current = LLMPipeline(selected, builder=llm.builder, runner=llm.runner)
    lifecycle = {'model_id': model.id, 'variant_id': variant.id,
                 'requests': 0, 'failed_requests': 0}

    def evaluate(sample):
        """Save the current sample, infer only this template, and return its decision."""
        provenance = dict(sample.manifest['followup'], model_id=model.id,
                          variant_id=variant.id, variant_ids=[variant.id])
        sample = replace(sample, manifest=dict(sample.manifest, followup=provenance))
        sample_path = writer.write(sample)
        LOGGER.info('Follow-up sample saved: %s', sample_path)
        root, prompts = current.prepare((sample_path,), run_id)[0]
        prompt = prompts[0]
        result = generate_one(session, prompt)
        comparison = compare_output(result, prompt, load_ground_truth(root / 'ground_truth.yaml'))
        current.writer.write_result(root, prompt, model, result, comparison)
        valid = comparison['output_schema_valid']
        lifecycle['requests'] += 1
        lifecycle['failed_requests'] += not valid
        action = comparison['parsed_output']['recommendation'] if valid else None
        LOGGER.info('Sample %s, %s/%s: %s', sample.sample_id, model.id,
                    variant.id, action or 'invalid/error; monitoring continues')
        ReviewExporter().export(root)
        write_json(root / 'completed.json', {'status': 'finished' if valid else 'finished_with_errors'})
        return {variant.id: action}

    pipeline = ScenePipeline(scene_config, plots=plots, on_sample=evaluate)
    started = perf_counter()
    LOGGER.info('Starting complete template replay: %s/%s', model.id, variant.id)
    try:
        with closing(pipeline.iter_samples(source, config_path=scenes_file)) as samples:
            for _ in samples:
                pass
    except BaseException as error:
        pipeline.close_followup('interrupted' if isinstance(error, KeyboardInterrupt) else 'orchestration_error')
        lifecycle['status'] = 'interrupted' if isinstance(error, KeyboardInterrupt) else 'failed'
        lifecycle['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        lifecycle.setdefault('status', 'finished')
        lifecycle['closed_sequences'] = sum(e['kind'] == 'followup_closed' for e in pipeline.events)
        lifecycle['closed_branches'] = sum(e['kind'] == 'followup_branch_closed' for e in pipeline.events)
        lifecycle['unresolved_sequences'] = sum(e['kind'] == 'followup_unresolved' for e in pipeline.events)
        lifecycle['elapsed_s'] = perf_counter() - started
        writer.write_events(pipeline.events)
        write_json(output / 'monitoring.json', lifecycle)
    LOGGER.info('Template replay finished: %s/%s', model.id, variant.id)
    return lifecycle
