import os
from fastapi import FastAPI, Request, HTTPException
from arq import create_pool
from arq.connections import RedisSettings

app = FastAPI(title="Autonomous Code Reviewer - API Gateway")

# Initialize the Arq Redis connection pool when the server boots up
@app.on_event("startup")
async def startup_event():
    # Looks for a local Redis instance. Adjust host/port if using Docker or cloud providers.
    app.state.redis_pool = await create_pool(RedisSettings(host="127.0.0.1", port=6379))

@app.on_event("shutdown")
async def shutdown_event():
    await app.state.redis_pool.close()

@app.post("/webhook/pr")
async def handle_github_webhook(request: Request):
    # 1. Enforce that this is explicitly a Pull Request event from GitHub
    github_event = request.headers.get("X-GitHub-Event")
    if not github_event:
        raise HTTPException(status_code=400, detail="Missing X-GitHub-Event header")
    
    if github_event != "pull_request":
        return {"status": "ignored", "reason": f"Unsupported event type: {github_event}"}

    payload = await request.json()
    action = payload.get("action")
    
    # 2. Only trigger on actions where code is introduced or changed
    if action not in ["opened", "reopened", "synchronize"]:
        return {"status": "ignored", "reason": f"Unsupported PR action: {action}"}

    # 3. Extract metadata required for downstream tracking and Git API interactions
    try:
        pr_metadata = {
            "repo_full_name": payload["repository"]["full_name"],
            "pr_number": payload["pull_request"]["number"],
            "title": payload["pull_request"]["title"],
            "diff_url": payload["pull_request"]["diff_url"],
            "base_sha": payload["pull_request"]["base"]["sha"],
            "head_sha": payload["pull_request"]["head"]["sha"],
            "mock_diff": payload.get("mock_diff", None)
        }
    except KeyError as e:
        raise HTTPException(status_code=422, detail=f"Missing expected payload field: {str(e)}")

    # 4. Enqueue the task securely into Redis. 
    # 'process_pull_request_review' matches the function name our worker expects.
    await app.state.redis_pool.enqueue_job("process_pull_request_review", pr_metadata)

    # 5. Instantly reply to GitHub with a 202 Accepted status
    return {
        "status": "queued",
        "message": "PR payload successfully received and enqueued into Redis.",
        "pr_number": pr_metadata["pr_number"]
    }