from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class IncidentInput(Strict):
    title: str | None = None
    description: str

    @field_validator('title', 'description', mode='before')
    @classmethod
    def clean(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator('title')
    @classmethod
    def title_length(cls, value):
        if value is not None and not 1 <= len(value) <= 200:
            raise ValueError('title must have 1–200 characters')
        return value

    @field_validator('description')
    @classmethod
    def description_length(cls, value):
        if not 1 <= len(value) <= 5000:
            raise ValueError('description must have 1–5000 characters')
        return value


class RunInput(Strict):
    evidence_ids: list[str] | None = Field(default=None, max_length=100)
    answer_ids: list[str] | None = Field(default=None, max_length=100)


class RefineInput(Strict):
    description: str = Field(min_length=1, max_length=5000)

    @field_validator('description', mode='before')
    @classmethod
    def clean(cls, value):
        return value.strip() if isinstance(value, str) else value


class RefineOutput(Strict):
    refined_alert: str = Field(min_length=1, max_length=5000)
    suggested_evidence: list[str] = Field(min_length=1, max_length=5)

    @field_validator('suggested_evidence')
    @classmethod
    def evidence_lengths(cls, values):
        if any(not value.strip() or len(value) > 200 for value in values):
            raise ValueError('Each evidence suggestion must have 1–200 characters')
        return values


class AnswerInput(Strict):
    option: str = Field(min_length=1, max_length=100)
    explanation: str | None = Field(default=None, max_length=5000)
    analyst_label: str = Field(default='Local analyst', min_length=1, max_length=200)


class FindingOutput(Strict):
    title: str = Field(min_length=1, max_length=200)
    claim: str = Field(min_length=1, max_length=3000)
    classification: Literal['observation', 'hypothesis']
    explanation: str = Field(max_length=4000)
    citation_refs: list[str] = Field(min_length=1, max_length=30)
    limitations: list[str] = Field(max_length=20)


class ModelOutput(Strict):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=4000)
    summary_refs: list[str] = Field(min_length=1, max_length=30)
    findings: list[FindingOutput] = Field(min_length=1, max_length=20)
    evidence_gaps: list[str] = Field(max_length=20)
    next_steps: list[str] = Field(max_length=20)


class ChatInput(Strict):
    message: str = Field(min_length=1, max_length=2000)

    @field_validator('message', mode='before')
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


class ChatOutput(Strict):
    answer: str = Field(min_length=1, max_length=5000)
    citation_refs: list[str] = Field(min_length=1, max_length=20)
    limitations: list[str] = Field(max_length=10)
    suggested_followups: list[str] = Field(max_length=4)


class PaymentChatInput(ChatInput):
    focus: str | None = Field(default=None, max_length=20)
