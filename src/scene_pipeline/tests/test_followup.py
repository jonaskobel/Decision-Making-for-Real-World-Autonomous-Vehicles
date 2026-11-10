"""Causal follow-ups remain active after the original trigger disappears."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from scene_pipeline import PipelineConfig, ScenePipeline, SceneSource
from scene_pipeline.config import load_config
from scene_pipeline.followup import FollowupConfig
from scene_pipeline.extraction.registry import ExtractorRegistry
from scene_pipeline.tests.fixtures import SyntheticExtractor, recording
from scene_pipeline.config import StoppedVehicleConfig


class FollowupTests(unittest.TestCase):
    """Exercise real state, window, analysis, camera and sample assembly."""

    def setUp(self):
        """Create an isolated synthetic recording source."""
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        path = self.root / 'fixture.mcap'
        path.write_bytes(b'fixture')
        self.source = SceneSource('fixture', (path,))
        self.config = PipelineConfig(followup=FollowupConfig(enabled=True),
                                    stopped=StoppedVehicleConfig(min_stationary_duration_s=0))

    def tearDown(self):
        """Release all test artifacts."""
        self.temp.cleanup()

    def run_sequence(self, actions, *, config=None, seconds=20, messages=None):
        """Return real samples and audit events for scripted feedback."""
        config = config or self.config
        decisions = iter(actions)
        pipeline = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)),
                                 plots=False, on_sample=lambda sample: next(decisions, 'WAIT'))
        messages = messages if messages is not None else recording(seconds, config.camera_topic, moving_after=6)
        return list(pipeline.iter_from_messages(self.source, messages)), pipeline.events

    def test_wait_wait_continue_after_blocker_moves(self):
        """A departed blocker must not terminate a still-waiting sequence."""
        samples, events = self.run_sequence(['WAIT', 'WAIT', 'CONTINUE_ROUTE'])
        self.assertEqual([int(x.manifest['confirmation_time_ns']) for x in samples],
                         [15_000_000_000, 20_000_000_000, 25_000_000_000])
        self.assertEqual([x.manifest['followup']['sample_index'] for x in samples], [0, 1, 2])
        self.assertEqual(samples[1].manifest['followup']['previous_sample_id'], samples[0].sample_id)
        self.assertEqual(len({x.manifest['followup']['sequence_id'] for x in samples}), 1)
        self.assertEqual(sum(x['kind'] == 'followup_closed' for x in events), 1)
        self.assertFalse(any(x['kind'] == 'followup_unresolved' for x in events))

    def test_every_terminal_action_stops_immediately(self):
        """Each configurable terminal action ends monitoring on its own first answer."""
        for action in self.config.followup.stop_actions:
            with self.subTest(action=action):
                samples, _ = self.run_sequence([action])
                self.assertEqual(len(samples), 1)

    def test_rolling_windows_and_non_tick_aligned_interval(self):
        """Fresh five-second windows may overlap; exact deadlines are not rounded to ticks."""
        config = replace(self.config, followup=replace(self.config.followup, sample_interval_s=.25))
        samples, _ = self.run_sequence(['WAIT', 'SLOW_DOWN', 'CONTINUE_ROUTE'], config=config)
        self.assertEqual([int(x.manifest['confirmation_time_ns']) for x in samples],
                         [15_000_000_000, 15_250_000_000, 15_500_000_000])
        self.assertEqual(int(samples[1].manifest['trigger_time_ns']), 10_250_000_000)
        for sample in samples:
            cutoff = int(sample.manifest['confirmation_time_ns'])
            self.assertLessEqual(int(sample.manifest['camera']['received_time_ns']), cutoff)

    def test_missing_camera_skips_without_shifting_grid(self):
        """A missing frame at t0+5 cannot close the sequence or shift t0+10."""
        messages = [m for m in recording(20, self.config.camera_topic, moving_after=6)
                    if not (m.topic == self.config.camera_topic and 19_500_000_000 <= m.received_ns <= 20_000_000_000)]
        samples, events = self.run_sequence(['WAIT', 'CONTINUE_ROUTE'], messages=messages)
        self.assertEqual([int(x.manifest['confirmation_time_ns']) for x in samples], [15_000_000_000, 25_000_000_000])
        self.assertEqual(samples[1].manifest['followup']['sample_index'], 2)
        self.assertTrue(any(e['kind'] == 'followup_sample_skipped' for e in events))

    def test_invalid_response_and_recording_end_are_unresolved(self):
        """Invalid responses schedule another attempt; EOF never means success."""
        samples, events = self.run_sequence([None, 'WAIT'], seconds=13)
        self.assertEqual(len(samples), 2)
        self.assertTrue(any(e['kind'] == 'followup_decision' and not e['response_valid'] for e in events))
        self.assertEqual(events[-1]['kind'], 'followup_unresolved')
        self.assertEqual(events[-1]['reason'], 'recording_end')

    def test_manual_timestamp_continues_past_initial_cutoff(self):
        """A manually chosen first sample also supports subsequent recording-time steps."""
        config = replace(self.config, manual_timestamp_ns=15_000_000_000)
        samples, _ = self.run_sequence(['WAIT', 'CONTINUE_ROUTE'], config=config)
        self.assertEqual([int(s.manifest['confirmation_time_ns']) for s in samples], [15_000_000_000, 20_000_000_000])

    def test_disabled_retains_once_per_episode_behavior(self):
        """The default scene exporter requires no callback and still emits only once."""
        config = replace(self.config, followup=FollowupConfig())
        pipeline = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)), plots=False)
        samples = list(pipeline.iter_from_messages(self.source, recording(20, config.camera_topic)))
        self.assertEqual(len(samples), 1)
        self.assertNotIn('followup', samples[0].manifest)

    def test_followup_plots_use_the_existing_plotter(self):
        """Both plot variants are generated for a new follow-up sample too."""
        actions = iter(['WAIT', 'CONTINUE_ROUTE'])
        pipeline = ScenePipeline(self.config, ExtractorRegistry((SyntheticExtractor(),)),
                                 plots=True, on_sample=lambda sample: next(actions))
        samples = list(pipeline.iter_from_messages(self.source,
                       recording(12, self.config.camera_topic, moving_after=6)))
        self.assertEqual(len(samples), 2)
        self.assertEqual(set(samples[1].plots), {'all', 'relevant'})

    def test_exclusive_timeframe_end_marks_sequence_unresolved(self):
        """No follow-up may use data at or after the configured exclusive end."""
        from scene_pipeline import TimeFrame
        config = replace(self.config, timeframe=TimeFrame(end_ns=20_000_000_000))
        samples, events = self.run_sequence(['WAIT'], config=config)
        self.assertEqual(len(samples), 1)
        self.assertEqual(events[-1]['reason'], 'timeframe_end')

    def test_template_branches_stop_independently(self):
        """A terminal template cannot stop another template that still returns WAIT."""
        replies = iter([{'a': 'CONTINUE_ROUTE', 'b': 'WAIT'},
                        {'b': 'WAIT'}, {'b': 'CONSIDER_PASSING_LEFT'}])
        pipeline = ScenePipeline(self.config, ExtractorRegistry((SyntheticExtractor(),)),
                                 plots=False, on_sample=lambda sample: next(replies))
        samples = list(pipeline.iter_from_messages(self.source,
                       recording(20, self.config.camera_topic, moving_after=6)))
        self.assertEqual(len(samples), 3)
        decisions = [e['branch_id'] for e in pipeline.events if e['kind'] == 'followup_decision']
        self.assertEqual(decisions, ['a', 'b', 'b', 'b'])
        self.assertEqual(sum(e['kind'] == 'followup_closed' for e in pipeline.events), 1)

    def test_config_validation_and_yaml(self):
        """Overlapping decisions, nan intervals and implicit missing feedback fail early."""
        for value in (0, -1, float('nan'), True, 1e-12):
            with self.subTest(value=value), self.assertRaises(ValueError):
                FollowupConfig(sample_interval_s=value)
        with self.assertRaises(ValueError):
            FollowupConfig(continue_actions=['WAIT'], stop_actions=['WAIT'])
        with self.assertRaises(ValueError):
            ScenePipeline(self.config)
        path = self.root / 'config.yml'
        path.write_text('followup:\n  enabled: true\n  sample_interval_s: 2.5\n')
        self.assertEqual(load_config(path).followup.sample_interval_s, 2.5)

class MonitoringIntegrationTests(unittest.TestCase):
    """Use the production writers, prompt builder and validator with a fake model."""

    def test_saved_samples_and_model_feedback_are_interleaved(self):
        """Load once, preserve invalid output, continue on error, and unload once."""
        from llm_pipeline.config import load_config as load_experiment
        from llm_pipeline.inference.runner import ModelRunner
        from llm_pipeline.monitoring import run_monitored_scene
        from scene_pipeline import SampleWriter

        class Session:
            """Scripted model with explicit resource lifecycle counts."""

            model_id = 'gemma4_12b'

            def __init__(self):
                """Prepare one initial WAIT, a bad response and a terminal action."""
                self.loads = self.unloads = self.requests = 0

            def load(self):
                """Count model loading without using weights."""
                self.loads += 1

            def unload(self):
                """Count resource release."""
                self.unloads += 1

            def generate(self, prompt):
                """Ensure current sample exists before returning a scripted answer."""
                self.requests += 1
                if self.requests == 2:
                    yield 'malformed'
                    return
                action = 'WAIT' if self.requests == 1 else 'CONTINUE_ROUTE'
                yield json.dumps(dict(scene_interpretation='NO_RELEVANT_OBSTRUCTION',
                                      recommendation=action, supporting_object_ids=[], reason_codes=[],
                                      required_checks=[], evidence_conflicts=[], explanation='Test observation.'))

        with TemporaryDirectory() as temp:
            root = Path(temp)
            bag = root / 'fixture.mcap'
            bag.write_bytes(b'fixture')
            source = SceneSource('fixture', (bag,))
            config = PipelineConfig(followup=FollowupConfig(enabled=True),
                                    stopped=StoppedVehicleConfig(min_stationary_duration_s=0))
            experiment = load_experiment(Path(__file__).resolve().parents[3] / 'experiments/configs/baseline.yaml')
            experiment = replace(experiment, models=tuple(m for m in experiment.models if m.id == 'gemma4_12b'),
                                 variants=tuple(v for v in experiment.variants if v.id == 'compact_facts'))
            session = Session()

            def scene_factory(config, *, plots, on_sample):
                """Inject synthetic recording IO while retaining the real pipeline."""
                scene = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)),
                                      plots=plots, on_sample=on_sample)
                scene.iter_samples = lambda *args, **kwargs: scene.iter_from_messages(
                    source, recording(20, config.camera_topic, moving_after=6))
                return scene

            with patch('llm_pipeline.monitoring.ScenePipeline', side_effect=scene_factory):
                output = run_monitored_scene(source, config, experiment, root / 'run', plots=False,
                                             runner=ModelRunner({'gemma4_12b': lambda config: session}))
            self.assertEqual((session.loads, session.unloads, session.requests), (1, 1, 3))
            output = output / 'gemma4_12b' / 'compact_facts'
            manifests = list(output.glob('sample_*/manifest.json'))
            self.assertEqual(len(manifests), 3)
            answers = list(output.glob('sample_*/llm_runs/*/models/*/*/validation.json'))
            self.assertEqual(len(answers), 3)
            self.assertEqual(sum(not json.loads(p.read_text())['output_schema_valid'] for p in answers), 1)
            report = json.loads((output / 'monitoring.json').read_text())
            self.assertEqual(report['failed_requests'], 1)
            self.assertEqual(report['status'], 'finished')
            events = [json.loads(x) for x in (output / 'events.jsonl').read_text().splitlines()]
            self.assertTrue(any(e['kind'] == 'followup_closed' for e in events))


class BaselineMonitoringTests(unittest.TestCase):
    """Every baseline model/template combination controls its own continuation."""

    def test_cli_models_option_selects_baseline_for_followup(self):
        """The familiar --models flag selects the complete experiment in follow-up mode."""
        import runpy
        import sys
        project = Path(__file__).resolve().parents[3]
        with TemporaryDirectory() as temp, patch.object(sys, 'argv', [
            'run.py', '--run-scene', 'fixture', '--scene-profile', 'profile_followup',
            '--followup', '--models', 'baseline', '--output', temp, '--no-plots',
        ]), patch('app_logging.logger.Logger'), patch('llm_pipeline.monitoring.run_monitored_scene') as run:
            runpy.run_path(str(project / 'dev/run.py'), run_name='__main__')
        experiment = run.call_args.args[2]
        self.assertEqual([m.id for m in experiment.models], ['qwen35_9b', 'gemma4_12b'])
        self.assertEqual(len(experiment.variants), 4)

    def test_failed_model_load_does_not_skip_remaining_baseline_models(self):
        """One unavailable backend is recorded and the next configured model still runs."""
        from types import SimpleNamespace
        from unittest.mock import Mock
        from llm_pipeline.config import load_config as load_experiment
        from llm_pipeline.inference.runner import ModelRunner
        from llm_pipeline.monitoring import run_monitored_scene
        experiment = load_experiment(Path(__file__).resolve().parents[3] / 'experiments/configs/baseline.yaml')
        answer = json.dumps(dict(scene_interpretation='NO_RELEVANT_OBSTRUCTION', recommendation='CONTINUE_ROUTE',
                                 supporting_object_ids=[], reason_codes=[], required_checks=[],
                                 evidence_conflicts=[], explanation='Test.'))
        failed = SimpleNamespace(model_id=experiment.models[0].id, load=Mock(side_effect=RuntimeError('missing model')),
                                 unload=Mock())
        available = SimpleNamespace(model_id=experiment.models[1].id, load=Mock(), unload=Mock(),
                                    generate=lambda prompt: iter([answer]))
        with TemporaryDirectory() as temp:
            path = Path(temp)
            bag = path / 'fixture.mcap'
            bag.write_bytes(b'fixture')
            source = SceneSource('fixture', (bag,))
            config = PipelineConfig(followup=FollowupConfig(enabled=True),
                                    stopped=StoppedVehicleConfig(min_stationary_duration_s=0))

            def scene_factory(config, *, plots, on_sample):
                """Replace only bag IO with synthetic, causal observations."""
                scene = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)), plots=plots, on_sample=on_sample)
                scene.iter_samples = lambda *args, **kwargs: scene.iter_from_messages(
                    source, recording(12, config.camera_topic, moving_after=6))
                return scene

            with patch('llm_pipeline.monitoring.ScenePipeline', side_effect=scene_factory):
                output = run_monitored_scene(source, config, experiment, path / 'run', plots=False,
                    runner=ModelRunner({failed.model_id: lambda config: failed,
                                        available.model_id: lambda config: available}))
            report = json.loads((output / 'monitoring.json').read_text())
            self.assertEqual(report['status'], 'finished_with_errors')
            self.assertEqual([x['status'] for x in report['models']], ['failed', 'finished'])
            self.assertEqual(report['models'][1]['requests'], len(experiment.variants))
            failed.unload.assert_called_once()
            available.unload.assert_called_once()

    def test_all_baseline_models_and_variants_are_used(self):
        """Finish every variant's full sequence before the next variant and next model."""
        from llm_pipeline.config import load_config as load_experiment
        from llm_pipeline.inference.runner import ModelRunner
        from llm_pipeline.monitoring import run_monitored_scene
        experiment = load_experiment(Path(__file__).resolve().parents[3] / 'experiments/configs/baseline.yaml')
        variants = [v.id for v in experiment.variants]
        lifecycle = []
        request_order = []
        sessions = {}

        class Session:
            """Deterministic replies varying by model and baseline variant."""

            def __init__(self, config):
                """Track request counts independently for every configured variant."""
                self.model_id = config.id
                self.calls = {v: 0 for v in variants}
                sessions[config.id] = self

            def load(self):
                """Record sequential weight ownership."""
                lifecycle.append(('load', self.model_id))

            def unload(self):
                """Record release before the next model loads."""
                lifecycle.append(('unload', self.model_id))

            def generate(self, prompt):
                """Stop variants on different steps, including one malformed answer."""
                variant = prompt.variant_id
                request_order.append((self.model_id, variant))
                self.calls[variant] += 1
                index = variants.index(variant)
                target = (1, 2, 3, 3)[index] if self.model_id == experiment.models[0].id else 1
                if self.model_id == experiment.models[0].id and index == 2 and self.calls[variant] == 1:
                    yield 'invalid JSON'
                    return
                action = 'CONTINUE_ROUTE' if self.calls[variant] >= target else 'WAIT'
                yield json.dumps(dict(scene_interpretation='NO_RELEVANT_OBSTRUCTION', recommendation=action,
                                      supporting_object_ids=[], reason_codes=[], required_checks=[],
                                      evidence_conflicts=[], explanation='Test.'))

        with TemporaryDirectory() as temp:
            root = Path(temp)
            bag = root / 'fixture.mcap'
            bag.write_bytes(b'fixture')
            source = SceneSource('fixture', (bag,))
            config = PipelineConfig(followup=FollowupConfig(enabled=True),
                                    stopped=StoppedVehicleConfig(min_stationary_duration_s=0))

            def scene_factory(config, *, plots, on_sample):
                """Replay identical synthetic observations independently for each model."""
                scene = ScenePipeline(config, ExtractorRegistry((SyntheticExtractor(),)),
                                      plots=plots, on_sample=on_sample)
                scene.iter_samples = lambda *args, **kwargs: scene.iter_from_messages(
                    source, recording(20, config.camera_topic, moving_after=6))
                return scene

            with patch('llm_pipeline.monitoring.ScenePipeline', side_effect=scene_factory):
                output = run_monitored_scene(source, config, experiment, root / 'run', plots=False,
                                             runner=ModelRunner({m.id: Session for m in experiment.models}))
            self.assertEqual(lifecycle, [(op, m.id) for m in experiment.models for op in ('load', 'unload')])
            first, second = [sessions[m.id] for m in experiment.models]
            self.assertEqual(list(first.calls.values()), [1, 2, 3, 3])
            self.assertEqual(list(second.calls.values()), [1, 1, 1, 1])
            expected_order = [(first.model_id, variant) for variant, count in zip(variants, (1, 2, 3, 3))
                              for _ in range(count)] + [(second.model_id, variant) for variant in variants]
            self.assertEqual(request_order, expected_order)
            for model in experiment.models:
                for variant in variants:
                    manifests = list((output / model.id / variant).glob('sample_*/manifest.json'))
                    initial = min((json.loads(p.read_text()) for p in manifests),
                                  key=lambda item: int(item['confirmation_time_ns']))
                    self.assertEqual(initial['followup']['sample_index'], 0)
                    self.assertEqual(int(initial['confirmation_time_ns']), 15_000_000_000)
                    self.assertEqual(initial['followup']['variant_id'], variant)

            self.assertEqual(len(list((output / first.model_id).glob('*/sample_*/manifest.json'))), 9)
            self.assertEqual(len(list((output / second.model_id).glob('*/sample_*/manifest.json'))), 4)
            report = json.loads((output / 'monitoring.json').read_text())
            self.assertEqual([m['model_id'] for m in report['models']], [m.id for m in experiment.models])
            self.assertEqual(report['variants'], variants)
            self.assertEqual(report['models'][0]['closed_branches'], 4)
            self.assertEqual(report['models'][0]['failed_requests'], 1)


if __name__ == '__main__':
    unittest.main()
