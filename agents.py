# agents.py
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from graph_state import ReviewState, AgentReview, EditorReport

# 1. Update to the latest production model string
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash", 
    google_api_key=os.getenv("GEMINI_API_KEY"),
    temperature=0.2
)

async def security_agent_node(state: ReviewState) -> dict:
    print("🕵️ [Agent] Running Security Analysis...")
    
    # 2. Add method="json_schema" to use Gemini's native structured constraint engine
    structured_llm = llm.with_structured_output(AgentReview, method="json_schema")
    
    system_prompt = (
        "You are an expert Security Engineer. Analyze the incoming git diff strictly for "
        "vulnerabilities (OWASP Top 10), hardcoded API keys, secrets, or bad data sanitation. "
        "If no vulnerabilities are present, return an object with agent_name='SecurityAgent' "
        "and comment='No security issues identified.' and severity='INFO'."
    )
    
    response = await structured_llm.ainvoke([
        ("system", system_prompt),
        ("human", f"Review this git diff:\n\n{state['pr_diff']}")
    ])
    
    response.agent_name = "SecurityAgent"
    return {"raw_agent_feedbacks": [response]}


async def architecture_agent_node(state: ReviewState) -> dict:
    print("📐 [Agent] Running Architecture & Performance Analysis...")
    
    # 2. Add method="json_schema" here as well
    structured_llm = llm.with_structured_output(AgentReview, method="json_schema")
    
    system_prompt = (
        "You are an expert Principal Software Architect. Analyze this git diff for performance bottlenecks, "
        "improper design patterns, lack of modularity, or unoptimized complexity. "
        "If the layout is solid, return an object with agent_name='ArchitectureAgent' "
        "and comment='Architecture is clean and robust.' and severity='INFO'."
    )
    
    response = await structured_llm.ainvoke([
        ("system", system_prompt),
        ("human", f"Review this git diff:\n\n{state['pr_diff']}")
    ])
    
    response.agent_name = "ArchitectureAgent"
    return {"raw_agent_feedbacks": [response]}


async def editor_node(state: ReviewState) -> dict:
    print("📝 [Agent] Chief Editor compiling and validating feedback reports...")
    
    structured_llm = llm.with_structured_output(EditorReport, method="json_schema")
    
    feedbacks_str = "\n\n".join([
        f"Agent: {f.agent_name} | File: {f.file_path} | Line: {f.line_number} | Severity: {f.severity}\nComment: {f.comment}"
        for f in state["raw_agent_feedbacks"]
    ])
    
    system_prompt = (
        "You are the Chief Code Review Editor. Your job is to take the raw feedback from our specialized "
        "agents, eliminate any duplicate findings, resolve contradictions, and synthesize a polished "
        "final report card for the developer. If there are critical or warning findings, approved must be False."
    )
    
    response = await structured_llm.ainvoke([
        ("system", system_prompt),
        ("human", f"Original PR Diff:\n{state['pr_diff']}\n\nAgent Feedbacks:\n{feedbacks_str}")
    ])
    
    current_iteration = state.get("iteration_count", 0) + 1
    
    # Check if any agent flagged a critical issue
    has_critical = any(f.severity == "CRITICAL" for f in response.curated_feedbacks)
    critique_instructions = ""
    
    # If there's a critical issue and we haven't looped too many times, prepare correction instructions
    if has_critical and current_iteration < 2:
        print("⚠️ [Editor] Critical issues found! Preparing correction constraints for Agent self-correction loop...")
        critique_instructions = (
            f"CRITICAL issue detected in previous pass. Re-evaluate the code with extreme caution. "
            f"Focus specifically on hardening the implementation against: {response.summary}"
        )
    
    return {
        "final_report": response.dict(),
        "iteration_count": current_iteration,
        "critique_instructions": critique_instructions,
        # Clear the feedback array so the next iteration doesn't append duplicate entries
        "raw_agent_feedbacks": [] if critique_instructions else state["raw_agent_feedbacks"]
    }