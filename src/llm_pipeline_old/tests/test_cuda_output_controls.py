"""Check real finite-response decoding, chat roles and InternVL prefilling offline."""

from contextlib import nullcontext
import json
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from jinja2 import Environment
from PIL import Image

from llm_pipeline_old.inference.cuda import request_arguments
from llm_pipeline_old.types import PreparedPrompt
from models_old.cuda_options import GenerationOptions
from models_old.generation_constraints import ResponseConstraint
from models_old.internvl35_cuda import InternVL35CUDA
from models_old.qwen35_cuda import Qwen35CUDA

CODES = [
    "WAIT",
    "STOP",
    "CONTINUE_ROUTE",
    "CONSIDER_PASSING_LEFT",
    "CONSIDER_PASSING_RIGHT",
]
RESPONSES = tuple(json.dumps({"action": code}, separators=(",", ":")) for code in CODES)
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["action"],
    "properties": {"action": {"type": "string", "enum": CODES}},
}


class CharacterTokenizer:
    """Use a reversible small vocabulary to exercise real generation without weights."""

    eos_token_id = 2

    def encode(self, text, *, add_special_tokens=False):
        """Encode each character separately, without BOS or EOS."""
        return [ord(character) + 3 for character in text]

    def decode(self, tokens, *, skip_special_tokens=True):
        """Decode characters while omitting the artificial special tokens."""
        return "".join(chr(int(token) - 3) for token in tokens if int(token) > 2)


class ResponseConstraintTests(unittest.TestCase):
    """All branches must terminate at an allowed response before EOS."""

    def test_every_permitted_response_is_reachable_and_eos_is_not_premature(self):
        """Traverse all five branches with a nonempty prompt-token prefix."""
        import torch

        tokenizer = CharacterTokenizer()
        constraint = ResponseConstraint(tokenizer, RESPONSES, input_length=2)
        self.assertEqual(constraint.max_new_tokens, max(map(len, RESPONSES)) + 1)
        for response in RESPONSES:
            generated = [1, 200]
            for token in tokenizer.encode(response):
                allowed = constraint(0, torch.tensor(generated))
                self.assertIn(token, allowed)
                self.assertNotIn(tokenizer.eos_token_id, allowed)
                generated.append(token)
            self.assertEqual(
                constraint(0, torch.tensor(generated)), [tokenizer.eos_token_id]
            )
        with self.assertRaisesRegex(ValueError, "prefixes"):
            constraint(0, torch.tensor([1, 200, *tokenizer.encode("<think>")]))

    def test_invalid_candidates_are_rejected(self):
        """Do not silently allow empty responses or a missing EOS token."""
        for responses in ([], "WAIT", [""], [None]):
            with self.subTest(responses=responses), self.assertRaises(ValueError):
                ResponseConstraint(CharacterTokenizer(), responses, 0)
        tokenizer = CharacterTokenizer()
        tokenizer.eos_token_id = None
        with self.assertRaisesRegex(ValueError, "EOS"):
            ResponseConstraint(tokenizer, RESPONSES, 0)

    def test_real_generate_returns_exact_json_and_enforces_token_budget(self):
        """A random tiny CPU model must obey the constraint through real generate()."""
        import torch
        from transformers import Qwen2Config, Qwen2ForCausalLM

        tokenizer = CharacterTokenizer()
        model = Qwen2ForCausalLM(
            Qwen2Config(
                vocab_size=260,
                hidden_size=16,
                intermediate_size=32,
                num_hidden_layers=1,
                num_attention_heads=2,
                num_key_value_heads=2,
                max_position_embeddings=256,
                bos_token_id=1,
                eos_token_id=2,
                pad_token_id=0,
            )
        ).eval()
        wrapper = Qwen35CUDA(autoload=False)
        wrapper._model = model
        wrapper._processor = SimpleNamespace(
            tokenizer=tokenizer, decode=tokenizer.decode
        )
        inputs = {
            "input_ids": torch.tensor([[1, 3, 4]]),
            "attention_mask": torch.ones((1, 3), dtype=torch.int64),
        }
        budget = ResponseConstraint(tokenizer, RESPONSES, 3).max_new_tokens
        with (
            patch.object(wrapper, "_prepare_inputs", return_value=(inputs, 3)),
            patch("torch.cuda.synchronize"),
            patch("torch.random.fork_rng", return_value=nullcontext()),
            patch("torch.cuda.default_generators", (MagicMock(),)),
        ):
            for temperature in (0, 0.2):
                answer = "".join(
                    wrapper.generate(
                        "DECIDE",
                        options=GenerationOptions(
                            temperature=temperature, max_tokens=budget
                        ),
                        allowed_responses=RESPONSES,
                    )
                )
                self.assertIn(answer, RESPONSES)
                self.assertEqual(set(json.loads(answer)), {"action"})
                self.assertLessEqual(wrapper.last_metrics["output_tokens"], budget)
                self.assertEqual(
                    wrapper.last_metrics["effective_max_new_tokens"], budget
                )
                self.assertEqual(
                    wrapper.last_metrics["allowed_responses"], list(RESPONSES)
                )
            with self.assertRaisesRegex(ValueError, "max_tokens"):
                list(
                    wrapper.generate(
                        "DECIDE",
                        options=GenerationOptions(max_tokens=budget - 1),
                        allowed_responses=RESPONSES,
                    )
                )


class CUDAChatControlTests(unittest.TestCase):
    """Keep scene evidence and image conventions while promoting system instructions."""

    def test_request_separates_only_the_known_leading_system_text(self):
        """Keep no-image notes, scene text and repeated resource text intact."""
        system = "Rule one.\n\nRule two.\n"
        body = "No front image is attached.\n\nEGO\n" + system + "OUTPUT"
        for prefix in ("SYSTEM\n" + system.strip() + "\n", system):
            prompt = PreparedPrompt(
                "s", "v", prefix + "\n" + body, None, SCHEMA, {"system_text": system}
            )
            text, kwargs = request_arguments(prompt)
            self.assertEqual(text, body)
            self.assertEqual(kwargs["system_prompt"], system.strip())
            self.assertEqual(kwargs["allowed_responses"], RESPONSES)
        plain = PreparedPrompt("s", "v", "EXACT", None, {}, {})
        self.assertEqual(request_arguments(plain), ("EXACT", {}))

    def test_other_schemas_are_not_replaced_by_a_single_action_constraint(self):
        """Multi-field contracts and malformed enums retain ordinary decoding."""
        for schema in (
            {**SCHEMA, "required": ["action", "explanation"]},
            {**SCHEMA, "additionalProperties": True},
            {**SCHEMA, "properties": {"action": {"type": "string", "enum": []}}},
            {**SCHEMA, "properties": {"action": {"type": "string", "enum": [1]}}},
        ):
            prompt = PreparedPrompt("s", "v", "EXACT", None, schema, {})
            self.assertNotIn("allowed_responses", request_arguments(prompt)[1])

    def test_internvl_prefill_follows_assistant_marker_without_template_mutation(self):
        """Both text-only and image requests keep real roles and one closed prefill."""
        import torch

        wrapper = InternVL35CUDA(autoload=False)
        template = (
            "{% for message in messages %}<|im_start|>{{message.role}}\n"
            "{% for part in message.content %}{% if part.type=='image' %}<IMG_CONTEXT>"
            "{% else %}{{part.text}}{% endif %}{% endfor %}<|im_end|>\n{% endfor %}"
            "{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}"
        )
        wrapper._processor = MagicMock()
        wrapper._processor.chat_template = template
        wrapper._processor.apply_chat_template.return_value = {
            "input_ids": torch.tensor([[1, 2]])
        }
        wrapper._model = SimpleNamespace(
            config=SimpleNamespace(max_position_embeddings=4096)
        )
        image = Image.new("RGB", (4, 4))
        try:
            for images in ([], [image]):
                with patch.object(
                    wrapper, "_move_inputs", side_effect=lambda inputs: inputs
                ):
                    wrapper._prepare_inputs(
                        "EVIDENCE", images, GenerationOptions(), system_prompt="RULES"
                    )
                call = wrapper.processor.apply_chat_template.call_args
                messages = call.args[0]
                self.assertEqual(
                    [message["role"] for message in messages], ["system", "user"]
                )
                self.assertEqual(
                    messages[0]["content"], [{"type": "text", "text": "RULES"}]
                )
                rendered = (
                    Environment()
                    .from_string(call.kwargs["chat_template"])
                    .render(
                        messages=messages,
                        add_generation_prompt=True,
                    )
                )
                self.assertTrue(
                    rendered.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")
                )
                self.assertEqual(rendered.count("<think>"), 1)
                self.assertEqual(rendered.count("<IMG_CONTEXT>"), len(images))
                if images:
                    self.assertIs(messages[1]["content"][0]["image"], image)
                self.assertEqual(wrapper.processor.chat_template, template)
        finally:
            image.close()
