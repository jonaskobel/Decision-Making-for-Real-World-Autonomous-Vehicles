"""Describe trigger configuration for reproducible sample manifests."""

from dataclasses import asdict, is_dataclass


def describe_rule(rule) -> dict:
    """Serialize a trigger or trigger group and its explicit parameters.

    Args:
        rule: Trigger or group with name/requires and optional config.
            Groups also provide triggers, operator, and require_same_anchor.

    Returns:
        JSON-compatible rule description including any child rules.
    """
    result = {
        "name": rule.name,
        "class": f"{type(rule).__module__}.{type(rule).__qualname__}",
        "requires": list(rule.requires),
    }
    if hasattr(rule, "triggers"):
        result.update(
            operator=rule.operator,
            require_same_anchor=rule.require_same_anchor,
            children=[describe_rule(child) for child in rule.triggers],
        )
    config = getattr(rule, "config", None)
    if is_dataclass(config):
        result["parameters"] = asdict(config)
    return result
