from typing import TypedDict, Optional


class AgentState(TypedDict):
    # Input
    code: str
    language: str

    # Produced by Analyzer
    ast_summary: str

    # Produced by Planner
    plan: list[str]

    # Produced by Analyzer
    bugs: list[dict]
    explanation: str

    # Produced by Fixer
    fixed_code: str

    # Produced by Verifier
    verification_passed: bool
    verification_notes: str

    # Retry control (Verifier → Fixer loop)
    retry_count: int