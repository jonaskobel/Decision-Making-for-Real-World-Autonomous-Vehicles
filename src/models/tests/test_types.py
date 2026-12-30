"""Common inputs should have the same meaning for either backend."""

import unittest

from models.types import GenerationConfig, ModelRequest


class RequestTests(unittest.TestCase):
    def test_text_only_preserves_the_exact_prompt(self):
        request = ModelRequest("EGO\n  speed 0.0m/s")
        self.assertEqual(request.messages(), [
            {"role": "user", "content": [{"type": "text", "text": request.prompt}]}
        ])

    def test_reject_invalid_settings_before_loading(self):
        for name, value in (
            ("max_tokens", 0), ("temperature", -0.1), ("temperature", float("nan")),
            ("temperature", True), ("top_p", True), ("top_p", 0),
            ("top_p", 1.1), ("top_k", -1), ("seed", -1),
        ):
            with self.subTest(name=name, value=value), self.assertRaisesRegex(ValueError, name):
                GenerationConfig(**{name: value})
