
from typing import Dict, Any
from app.mcp.base import McpTool
from github import Github
import os

class GithubTool(McpTool):
    name = "github"
    description = "Minimal GitHub ops (comment on PR, create issue)"
    params_schema = {"type":"object","properties":{"op":{"type":"string","enum":["comment_pr","create_issue"]},"repo":{"type":"string"},"number":{"type":"integer"},"title":{"type":"string"},"body":{"type":"string"}},"required":["op","repo"]}
    async def invoke(self, **k) -> Dict[str, Any]:
        token = os.getenv("GITHUB_TOKEN")
        gh = Github(token) if token else Github()
        repo = gh.get_repo(k["repo"])
        if k["op"]=="comment_pr":
            pr = repo.get_pull(k["number"])
            c = pr.create_issue_comment(k.get("body", "(no body)"))
            return {"comment_id": c.id}
        if k["op"]=="create_issue":
            i = repo.create_issue(title=k.get("title","(no title)"), body=k.get("body",""))
            return {"issue": i.number}
        raise ValueError("bad op")

TOOL = GithubTool()
