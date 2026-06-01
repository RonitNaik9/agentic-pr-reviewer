# graph_state.py
import operator
from typing import List, Dict, Any, TypedDict, Annotated  # <-- Added Annotated
from pydantic import BaseModel, Field

class AgentReview(BaseModel):
    """The structured schema every individual agent must output."""
    agent_name: str = Field(description="Name of the reviewing agent")
    file_path: str = Field(description="Path to the file being reviewed")
    line_number: int = Field(description="Target line number (0 if general feedback)")
    severity: str = Field(description="CRITICAL, WARNING, or INFO")
    comment: str = Field(description="Detailed architectural critique and suggestions")

class EditorReport(BaseModel):
    """The unified, verified feedback compiled by the Editor node."""
    approved: bool = Field(description="True if code is pristine, False if adjustments are needed")
    curated_feedbacks: List[AgentReview] = Field(description="Filtered list of non-contradictory feedbacks")
    summary: str = Field(description="Overall markdown summary statement for the PR author")

class ReviewState(TypedDict):
    """The shared global state that travels across our LangGraph nodes."""
    pr_metadata: Dict[str, Any]
    pr_diff: str
    iteration_count: int
    
    # --- CHANGE THIS LINE ---
    # Annotated with operator.add tells LangGraph: "Don't overwrite this! Append to it."
    raw_agent_feedbacks: Annotated[List[AgentReview], operator.add]
    
    critique_instructions: str
    final_report: Dict[str, Any]