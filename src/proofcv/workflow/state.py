from typing import TypedDict

from langchain_core.messages import BaseMessage

from proofcv.schemas import Finding, Match, Requirement


class WorkflowError(ValueError):
    pass


class Investigation(TypedDict):
    groups: tuple[tuple[Requirement, ...], ...]
    position: int
    messages: list[BaseMessage]
    seen: dict[str, list[str]]
    queries: dict[str, list[str]]
    trace: list[dict]
    matches: list[Match]
    findings: dict[str, dict[str, Finding]]
    attempts: int
    observed_tool: bool
    corrected: bool
    reply: BaseMessage | None
    stop_reason: str
    pending: list[str]
    halt: str
    force: str
