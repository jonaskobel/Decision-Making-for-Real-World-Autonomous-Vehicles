"""Check backend selection and session lifetime without model weights."""

import unittest

from models import manager, pipeline
from models.gguf.catalog import MODELS as GGUF_MODELS
from models.gguf.session import GGUFSession
from models.transformers.catalog import MODELS as TRANSFORMERS_MODELS
from models.transformers.session import TransformersSession


class ManagerTests(unittest.TestCase):
    def test_create_model_selects_the_spec_without_loading(self):
        def unexpected_load(model):
            self.fail("create_model must not load weights")

        for model_id, model_type, catalog in (
            ("qwen35_4b_cuda", TransformersSession, TRANSFORMERS_MODELS),
            ("qwen38_27b_gguf", GGUFSession, GGUF_MODELS),
        ):
            with self.subTest(model_id=model_id):
                self.addCleanup(setattr, model_type, "load", model_type.load)
                model_type.load = unexpected_load
                model = manager.create_model(model_id)
                self.assertIsInstance(model, model_type)
                self.assertIs(model.spec, catalog[model_id])

    def test_unknown_model(self):
        with self.assertRaisesRegex(ValueError, "^Unknown model: missing_cuda$"):
            manager.create_model("missing_cuda")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        events = self.events = []

        class RecordingModel:
            def __init__(self, model_id):
                self.id = model_id
                events.append(("create", model_id))

            def load(self):
                events.append(("load", self.id))
                if self.id == "broken":
                    raise RuntimeError("load failed")

            def generate(self, request, config):
                events.append(("generate", self.id, request, config))
                if request == "fail":
                    raise RuntimeError("generation failed")
                return (self.id, request)

            def unload(self):
                events.append(("unload", self.id))

        self.addCleanup(setattr, manager, "create_model", manager.create_model)
        manager.create_model = RecordingModel

    def test_each_model_processes_both_requests_before_the_next_load(self):
        config = object()
        results = pipeline.run_models(["a", "b"], [1, 2], config)
        self.assertEqual(list(results), [("a", 1), ("a", 2), ("b", 1), ("b", 2)])
        self.assertEqual(self.events, [
            ("create", "a"), ("load", "a"),
            ("generate", "a", 1, config), ("generate", "a", 2, config),
            ("unload", "a"),
            ("create", "b"), ("load", "b"),
            ("generate", "b", 1, config), ("generate", "b", 2, config),
            ("unload", "b"),
        ])

    def test_load_failure_releases_the_model(self):
        with self.assertRaisesRegex(RuntimeError, "load failed"):
            pipeline.run_models(["broken"], [1], None)
        self.assertEqual(self.events, [("create", "broken"), ("load", "broken"), ("unload", "broken")])

    def test_generation_failure_releases_the_model(self):
        with self.assertRaisesRegex(RuntimeError, "generation failed"):
            pipeline.run_models(["a"], ["fail"], None)
        self.assertEqual(self.events[-1], ("unload", "a"))
