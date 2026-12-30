"""Inputs and outputs shared by model sessions."""

import base64
from dataclasses import dataclass
import math
from mimetypes import guess_type
from pathlib import Path


@dataclass(frozen=True)
class ModelRequest:
    """One user prompt with optional system instructions and camera image."""

    prompt: str
    system_prompt: str | None = None
    image: Path | None = None

    def messages(self) -> list[dict]:
        """Build the same chat messages for both backends from local inputs.

        messages = [
            {
                "role": "system",
                "content": "You are a driving assistant.",
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
                        },
                    },
                    {
                        "type": "text",
                        "text": "The vehicle ahead is stationary. What should we do?",
                    },
                ],
            },
        ]

        """
        messages = []
        if self.system_prompt:
            system_message = {
                "role": "system",
                "content": self.system_prompt,
            }
            messages.append(system_message)

        user_content = []
        if self.image is not None:
            mime_type, _ = guess_type(self.image.name)
            if mime_type not in {"image/jpeg", "image/png"}:
                raise ValueError(f"Expected a JPEG or PNG image: {self.image}")

            # For larger comparisons we could encode each image once across models.
            image_bytes = self.image.read_bytes()
            encoded_image = base64.b64encode(image_bytes).decode("ascii")
            image_url = f"data:{mime_type};base64,{encoded_image}"

            image_content = {
                "type": "image_url",
                "image_url": {"url": image_url},
            }
            user_content.append(image_content)

        text_content = {
            "type": "text",
            "text": self.prompt,
        }
        user_content.append(text_content)

        user_message = {
            "role": "user",
            "content": user_content,
        }
        messages.append(user_message)
        return messages


@dataclass(frozen=True)
class GenerationConfig:
    """Generation settings shared across a run."""

    max_tokens: int = 1024
    temperature: float = 0.0
    top_p: float = 0.95
    top_k: int = 20
    seed: int = 42

    def __post_init__(self) -> None:
        """Reject invalid decoding limits before either backend loads weights."""
        if type(self.max_tokens) is not int or self.max_tokens < 1:
            raise ValueError("max_tokens must be a positive integer")
        if (
            type(self.temperature) not in (int, float)
            or not 0 <= self.temperature < math.inf
        ):
            raise ValueError("temperature must be finite and nonnegative")
        if type(self.top_p) not in (int, float) or not 0 < self.top_p <= 1:
            raise ValueError("top_p must be in (0, 1]")
        if type(self.top_k) is not int or self.top_k < 0:
            raise ValueError("top_k must be a nonnegative integer")
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError("seed must be a nonnegative integer")


@dataclass(frozen=True)
class ModelResult:
    """One response with inference duration in seconds, excluding loading."""

    model_id: str
    text: str
    inference_time_s: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None

    def __post_init__(self) -> None:
        """Treat empty decoded output consistently across both backends."""
        if self.error is None and (
            not isinstance(self.text, str) or not self.text.strip()
        ):
            raise ValueError(f"{self.model_id} returned no final answer")
