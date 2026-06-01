# graph.py
from langgraph.graph import StateGraph, START, END
from graph_state import ReviewState
from agents import security_agent_node, architecture_agent_node, editor_node

def router_landing_node(state: ReviewState) -> dict:
    """A clean pass-through node that acts as a target for the loop-back router."""
    print("🔄 [Router] Re-routing state back to agents for parallel execution...")
    return {}

def route_based_on_validation(state: ReviewState) -> str:
    if state.get("critique_instructions"):
        print(f"🔄 [Router] State validation failed (Iteration {state['iteration_count']}). Routing back!")
        return "loop_back"
    
    print("✅ [Router] State validation passed or max iterations reached. Terminating graph execution.")
    return "end"

def build_review_workflow():
    workflow = StateGraph(ReviewState)
    
    # 1. Register our operational nodes + our new landing node
    workflow.add_node("security_agent", security_agent_node)
    workflow.add_node("architecture_agent", architecture_agent_node)
    workflow.add_node("editor", editor_node)
    workflow.add_node("router_landing", router_landing_node) # <-- Added landing node
    
    # 2. Map fixed parallel execution branches from START
    workflow.add_edge(START, "security_agent")
    workflow.add_edge(START, "architecture_agent")
    
    # 3. Converge parallel worker results back to the Editor
    workflow.add_edge("security_agent", "editor")
    workflow.add_edge("architecture_agent", "editor")
    
    # 4. Draw a fixed parallel split out of the landing node
    workflow.add_edge("router_landing", "security_agent")
    workflow.add_edge("router_landing", "architecture_agent")
    
    # 5. Route conditionally from the Editor to either our landing node or END
    workflow.add_conditional_edges(
        "editor",
        route_based_on_validation,
        {
            "loop_back": "router_landing",  # <-- Clear string target name!
            "end": END
        }
    )
    
    return workflow.compile()

review_graph = build_review_workflow()