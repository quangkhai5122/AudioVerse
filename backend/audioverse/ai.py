"""Non-production AI contract with deterministic demo implementation and T006 gateway exports.

No third-party requests or voice cloning. LLM candidates never modify canonical state.
"""
from dataclasses import dataclass
from typing import Protocol

from audioverse.narrative_ai import (
    DeterministicMockAdapter,
    DisabledExternalLLMAdapter,
    GenerationBudget,
    NarrativeGateway,
    NarrativeGatewayError,
    NarrativeLLMAdapter,
    ProviderTransientError,
    ScenePlan,
    VietnameseStyleGuide,
    WriterDraftOutput,
    detect_prompt_injection,
    moderate_content,
    retrieve_episodic_memory,
    validate_scene_plan,
    validate_writer_draft,
    wrap_untrusted_data,
)

__all__ = [
    "DemoNarrativeProvider",
    "DeterministicMockAdapter",
    "DisabledExternalLLMAdapter",
    "DisabledRemoteProvider",
    "GenerationBudget",
    "NarrativeDraft",
    "NarrativeGateway",
    "NarrativeGatewayError",
    "NarrativeLLMAdapter",
    "NarrativeProvider",
    "ProviderTransientError",
    "ScenePlan",
    "VietnameseStyleGuide",
    "WriterDraftOutput",
    "detect_prompt_injection",
    "moderate_content",
    "retrieve_episodic_memory",
    "validate_scene_plan",
    "validate_writer_draft",
    "wrap_untrusted_data",
]


@dataclass(frozen=True)
class NarrativeDraft:
    narration: str
    provider: str
    requires_human_review: bool = True


class NarrativeProvider(Protocol):
    def draft(self, approved_scene: str, memory_notes: list[str]) -> NarrativeDraft:
        ...


class DemoNarrativeProvider:
    def draft(self, approved_scene: str, memory_notes: list[str]) -> NarrativeDraft:
        notes = " ".join(memory_notes)
        return NarrativeDraft(narration=f"{approved_scene} {notes}".strip(),
                              provider="deterministic-demo", requires_human_review=False)


class DisabledRemoteProvider:
    def draft(self, approved_scene: str, memory_notes: list[str]) -> NarrativeDraft:
        raise RuntimeError("Remote AI is intentionally disabled until T006 and content-rights gate")
