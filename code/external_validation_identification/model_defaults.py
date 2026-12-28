"""Model defaults shared by full-text assessment and debate."""

DEFAULT_MODELS = {"openai": "gpt-5.4", "qwen": "qwen2.5-vl-max"}
MODEL_HELP = "Model name; defaults to " + " or ".join(DEFAULT_MODELS.values())


def default_model(provider: str) -> str:
    return DEFAULT_MODELS[provider]
