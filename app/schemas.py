from typing import Any

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    resume_text: str = Field(..., min_length=20)
    job_description: str = Field(..., min_length=20)
    candidate_name: str = "候选人"
    target_position: str = "AI Agent 开发工程师"
    use_llm: bool = True


class UploadResponse(BaseModel):
    filename: str
    content: str
    length: int


class AgentStep(BaseModel):
    agent: str
    status: str
    summary: str
    duration_ms: int


class MatchScore(BaseModel):
    overall: int
    skill: int
    project: int
    education: int
    keyword_coverage: int


class AnalyzeResponse(BaseModel):
    fallback_used: bool
    llm_used: bool
    candidate_name: str
    target_position: str
    steps: list[AgentStep]
    resume_profile: dict[str, Any]
    job_profile: dict[str, Any]
    match_score: MatchScore
    matched_keywords: list[str]
    missing_keywords: list[str]
    risks: list[str]
    rewrite: dict[str, Any]
    greetings: dict[str, str]
    interview: dict[str, Any]
    final_report: str
