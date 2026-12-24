from typing import TypedDict

from langchain_core.messages import BaseMessage

from proofcv.schemas import Finding, Match, Requirement


class WorkflowError(ValueError):
    pass


class Investigation(TypedDict):
    requirements: tuple[Requirement, ...]
    position: int
    messages: list[BaseMessage]
    seen: list[str]
    queries: list[str]
    trace: list[dict]
    matches: list[Match]
    findings: dict[str, Finding]
    attempts: int
    reply: BaseMessage | None
    stop_reason: str
