"""接口约束与基础版领域枚举。"""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

JudgmentStatus = Literal['useful', 'irrelevant', 'conditional', 'conflict', 'insufficient', 'uncertain']
ExperienceStatus = Literal['reference', 'hypothesis', 'verified']
ProfileCategory = Literal['situation', 'method', 'judgment', 'verified', 'hypothesis', 'question']


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class TaskInput(Input):
    title: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=3, max_length=2000)
    context: str = Field(default='', max_length=3000)


class TextInput(Input):
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=120000)
    source: str = Field(default='', max_length=1000)


class RunInput(Input):
    request_id: str = Field(min_length=8, max_length=80)
    consent: bool = False
    preview_digest: str = Field(default='', max_length=80)


class JudgmentInput(Input):
    status: JudgmentStatus | None
    expected_revision: int = Field(ge=1)
    reason: str = Field(default='', max_length=2000)
    correction: str = Field(default='', max_length=3000)
    feedback_use_consent: bool = False


class SelectionInput(Input):
    candidate_ids: list[str] = Field(min_length=1, max_length=8)


class ProposalInput(SelectionInput):
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=5000)
    conditions: str = Field(default='', max_length=2000)
    status: ExperienceStatus = 'hypothesis'


class ConfirmInput(Input):
    expected_revision: int = Field(ge=1)
    profile_revision: int = Field(ge=1)
    request_id: str = Field(min_length=8, max_length=80)
    verified_ack: bool = False


class ProfileEntry(Input):
    id: str = Field(min_length=1, max_length=80)
    category: ProfileCategory
    content: str = Field(min_length=1, max_length=2000)
    scope: str = Field(default='', max_length=500)
    is_demo: bool = False


class ProfileInput(Input):
    expected_revision: int = Field(ge=1)
    entries: list[ProfileEntry] = Field(max_length=60)


class ValidationInput(Input):
    context: str = Field(min_length=1, max_length=2000)
    action: str = Field(min_length=1, max_length=3000)
    observation: str = Field(min_length=1, max_length=3000)
    conclusion: Literal['helpful', 'unhelpful', 'uncertain'] = 'uncertain'
    limitations: str = Field(default='', max_length=2000)


class ExperienceUpdate(Input):
    expected_revision: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1, max_length=5000)
    conditions: str = Field(default='', max_length=2000)
    status: ExperienceStatus
    verified_ack: bool = False


class SettingsInput(Input):
    mode: Literal['local', 'api'] = 'local'
    api_base: str = Field(default='https://api.openai.com/v1', max_length=500)
    model: str = Field(default='', max_length=200)
    api_key: str | None = Field(default=None, max_length=500)
    clear_key: bool = False


class ExtractedCandidate(Input):
    claim: str = Field(min_length=1, max_length=300)
    paraphrase: str = Field(min_length=1, max_length=1500)
    segment_id: str
    quote: str = Field(min_length=1, max_length=1200)
    relevance: str = Field(max_length=1500)
    conditions: str = Field(max_length=1500)
    limitations: str = Field(max_length=1500)
    relation: Literal['supplement', 'duplicate', 'conflict', 'outside']
    uncertainty: str = Field(max_length=1500)


class Extraction(Input):
    candidates: list[ExtractedCandidate] = Field(max_length=8)
