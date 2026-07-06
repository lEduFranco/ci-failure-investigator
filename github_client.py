"""
Client cru para a API REST do GitHub.

Usa apenas `requests`, sem SDKs de alto nível como PyGithub, para manter
explícito exatamente quais chamadas HTTP o agente faz.
"""

import base64

import requests

GITHUB_API_URL = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str, owner: str, repo: str):
        self.owner = owner
        self.repo = repo
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            }
        )

    def get_workflow_run(self, run_id: int) -> dict:
        url = f"{GITHUB_API_URL}/repos/{self.owner}/{self.repo}/actions/runs/{run_id}"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

    def list_run_jobs(self, run_id: int) -> list:
        url = f"{GITHUB_API_URL}/repos/{self.owner}/{self.repo}/actions/runs/{run_id}/jobs"
        response = self.session.get(url, params={"per_page": 100})
        response.raise_for_status()
        return response.json().get("jobs", [])

    def get_job_logs(self, job_id: int) -> str:
        url = f"{GITHUB_API_URL}/repos/{self.owner}/{self.repo}/actions/jobs/{job_id}/logs"
        response = self.session.get(url)

        if response.status_code == 410:
            return ""

        response.raise_for_status()
        return response.text

    def search_code(self, query: str) -> list:
        url = f"{GITHUB_API_URL}/search/code"
        qualified_query = f"{query} repo:{self.owner}/{self.repo}"
        response = self.session.get(url, params={"q": qualified_query, "per_page": 20})

        if response.status_code in (403, 422):
            return []

        response.raise_for_status()
        return response.json().get("items", [])

    def get_file_content(self, path: str, ref: str) -> str:
        url = f"{GITHUB_API_URL}/repos/{self.owner}/{self.repo}/contents/{path}"
        response = self.session.get(url, params={"ref": ref})

        if response.status_code == 404:
            return ""

        response.raise_for_status()
        data = response.json()

        content = data.get("content")
        if not content:
            return ""

        encoding = data.get("encoding", "base64")
        if encoding == "base64":
            return base64.b64decode(content).decode("utf-8", errors="replace")

        return content

    def post_commit_comment(self, commit_sha: str, body: str) -> dict:
        url = f"{GITHUB_API_URL}/repos/{self.owner}/{self.repo}/commits/{commit_sha}/comments"
        response = self.session.post(url, json={"body": body})
        response.raise_for_status()
        return response.json()
