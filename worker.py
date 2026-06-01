# worker.py
import os
import asyncio
import httpx
from arq import worker
from arq.connections import RedisSettings

# Import your compiled LangGraph workflow topology
from graph import review_graph

async def post_github_comment(repo_full_name: str, pr_number: int, comment_body: str):
    """
    Posts the compiled multi-agent code review report card directly 
    to the target GitHub Pull Request comment section.
    """
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("⚠️ [GitHub] GITHUB_TOKEN not found in environment variables. Skipping comment post.")
        return

    # GitHub routes pull request comments through their issues endpoint API
    url = f"https://api.github.com/repos/{repo_full_name}/issues/{pr_number}/comments"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    
    payload = {"body": comment_body}

    async with httpx.AsyncClient() as client:
        try:
            print(f"🚀 [GitHub] Dispatching final review report card to PR #{pr_number}...")
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code == 201:
                print("🏁 [GitHub] Comment successfully published to the Pull Request!")
            else:
                print(f"❌ [GitHub] Failed to post comment. Status: {response.status_code}, Response: {response.text}")
        except Exception as e:
            print(f"❌ [GitHub] Error communicating with GitHub API: {str(e)}")

async def process_pull_request_review(ctx, pr_metadata: dict):
    """
    Asynchronous worker task triggered by Redis queue events.
    Decouples payload ingestion from core machine learning / graph processing.
    """
    print(f"\n📥 [Worker] Retrieved job from Redis: PR #{pr_metadata['pr_number']} on {pr_metadata['repo_full_name']}")
    
    diff_url = pr_metadata["diff_url"]
    pr_diff = ""

    # 1. Check if a local simulated mock diff was passed into the payload execution context
    if pr_metadata.get("mock_diff"):
        pr_diff = pr_metadata["mock_diff"]
        print("📄 [Worker] Using simulated mock diff from request payload.")
    else:
        # Fall back to live network extraction if no mock payload is present
        async with httpx.AsyncClient() as client:
            try:
                # follow_redirects=True allows hitting raw storage layers safely (like GitHub S3 mirrors)
                response = await client.get(diff_url, follow_redirects=True)
                if response.status_code == 200:
                    pr_diff = response.text
                    print(f"📄 [Worker] Successfully pulled code diff. Length: {len(pr_diff)} characters.")
                else:
                    print(f"❌ [Worker] Failed to download git diff. Status: {response.status_code}")
                    return  # Gracefully halt task worker thread if file is missing
            except Exception as e:
                print(f"❌ [Worker] Network exception occurred while fetching diff: {str(e)}")
                return

    # 2. Construct the pristine initial state schema for our LangGraph runtime engine
    initial_state = {
        "pr_metadata": pr_metadata,
        "pr_diff": pr_diff,
        "iteration_count": 0,
        "raw_agent_feedbacks": [],
        "critique_instructions": "",
        "final_report": {}
    }
    
    # 3. Hand off control loop to the multi-agent orchestration runtime
    try:
        print("[Worker] Invoking multi-agent state graph pipeline...")
        final_output = await review_graph.ainvoke(initial_state)
        
        summary_report = final_output["final_report"]["summary"]
        print("\n[Worker] Pipeline Completed Successfully! Final Editor Output Summary:")
        print(summary_report)

        await post_github_comment(
            repo_full_name=pr_metadata["repo_full_name"],
            pr_number=pr_metadata["pr_number"],
            comment_body=summary_report
        )
        
    except Exception as e:
        print(f"❌ [Worker] Critical failure during agent graph execution: {str(e)}")


# Arq deployment settings configuration blueprint
class WorkerSettings:
    # Binds our queue consumer to the target background handling task
    functions = [process_pull_request_review]
    
    # Connection parameters targeted directly at our local Redis in-memory broker instance
    redis_settings = RedisSettings(host="127.0.0.1", port=6379)
    
    # Production Core System Edge: Concurrency limiting.
    # Prevents worker processing from overwhelming upstream LLM API token rate/minute limits.
    max_jobs = 2