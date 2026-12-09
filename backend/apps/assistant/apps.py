from django.apps import AppConfig


class AssistantConfig(AppConfig):
    """The help assistant (X10.5, ADR-X102): answers from rules, a question bank and the user's
    own records. No AI model: the engine sits behind an interface (``engine.Engine``)."""

    name = "apps.assistant"
    label = "assistant"
    verbose_name = "সহায়ক"
