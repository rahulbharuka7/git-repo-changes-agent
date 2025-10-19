"""Data models for the git changes agent."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class DiffHunk(BaseModel):
    """Represents a single diff hunk."""
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    patch: str


class FileChange(BaseModel):
    """Represents changes to a single file."""
    path: str
    status: Literal["A", "M", "D", "R", "C"]  # Added, Modified, Deleted, Renamed, Copied
    language: Optional[str] = None
    hunks: List[DiffHunk] = Field(default_factory=list)


class PRInfo(BaseModel):
    """Pull request information."""
    title: Optional[str] = None
    body: Optional[str] = None
    labels: List[str] = Field(default_factory=list)
    number: Optional[int] = None


class DiffData(BaseModel):
    """Complete diff data structure."""
    base: str
    head: str
    files: List[FileChange]
    commit_messages: List[str] = Field(default_factory=list)
    pr: Optional[PRInfo] = None


class RelevanceClassification(BaseModel):
    """Classification of relevant changes."""
    api_changes: List[str] = Field(default_factory=list)
    cli_changes: List[str] = Field(default_factory=list)
    config_changes: List[str] = Field(default_factory=list)
    deps_changes: List[str] = Field(default_factory=list)
    other: List[str] = Field(default_factory=list)


class Evidence(BaseModel):
    """Evidence linking plan to diff."""
    files: List[str]
    lines: List[str]  # Format: "+120-150" or "-50-60"


class DocUpdateItem(BaseModel):
    """Single documentation update item."""
    section_anchor: str
    rationale: str
    evidence: Evidence
    change_type: Literal["modify", "add", "remove"]
    replacement_text: str


class DocUpdatePlan(BaseModel):
    """Complete documentation update plan."""
    risk_level: Literal["low", "medium", "high"]
    doc_update_plan: List[DocUpdateItem] = Field(default_factory=list)


class ValidationResult(BaseModel):
    """Result of validation checks."""
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
