"""Restrict native generation to a finite set of complete response texts."""

from collections.abc import Sequence


class ResponseConstraint:
    """Allow only token prefixes of the supplied responses, then an EOS token."""

    def __init__(self, tokenizer, responses: Sequence[str], input_length: int):
        """Build a small prefix lookup without importing Torch.

        Args: tokenizer provides encode/decode and eos_token_id; responses are
            exact permitted texts; input_length excludes the existing prompt
            from the callback's full token sequence.
        Raises: ValueError for empty responses, lossy tokenization or missing EOS.
        """
        if isinstance(responses, str) or not responses:
            raise ValueError("allowed_responses must be a nonempty sequence of texts")
        self.eos_token_id = tokenizer.eos_token_id
        if type(self.eos_token_id) is not int:
            raise ValueError("Constrained responses require a tokenizer EOS token")
        self.input_length = input_length
        self.prefixes: dict[tuple[int, ...], set[int]] = {}
        self.max_new_tokens = 0
        for response in responses:
            if not isinstance(response, str) or not response:
                raise ValueError("Each allowed response must be nonempty text")
            tokens = tuple(tokenizer.encode(response, add_special_tokens=False))
            if (not tokens or self.eos_token_id in tokens
                    or tokenizer.decode(tokens, skip_special_tokens=True) != response):
                raise ValueError("Allowed response must round-trip through the tokenizer")
            self.max_new_tokens = max(self.max_new_tokens, len(tokens) + 1)
            for index, token in enumerate(tokens):
                self.prefixes.setdefault(tokens[:index], set()).add(token)
            self.prefixes.setdefault(tokens, set()).add(self.eos_token_id)

    def __call__(self, batch_id: int, input_ids) -> list[int]:
        """Return allowed next tokens; reject any prefix outside the response set."""
        prefix = tuple(input_ids[self.input_length:].tolist())
        if prefix not in self.prefixes:
            raise ValueError("Generated tokens left the allowed response prefixes")
        return sorted(self.prefixes[prefix])
