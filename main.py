"""
Ponto de entrada do agente investigador de falhas de CI.

Lê o contexto do GitHub Actions (evento workflow_run), executa o agente
sobre a run que falhou e, se houver um diagnóstico, publica um comentário
no commit correspondente.
"""

import json
import os
import sys

from agent import CIFailureInvestigator
from github_client import GitHubClient

REQUIRED_ENV_VARS = [
    "GITHUB_TOKEN",
    "ANTHROPIC_API_KEY",
    "GITHUB_EVENT_PATH",
    "GITHUB_REPOSITORY",
]


def load_env():
    missing = [name for name in REQUIRED_ENV_VARS if not os.environ.get(name)]
    if missing:
        print(
            f"Erro: variáveis de ambiente ausentes: {', '.join(missing)}",
            file=sys.stderr,
        )
        sys.exit(1)

    return {name: os.environ[name] for name in REQUIRED_ENV_VARS}


def load_workflow_run(event_path: str) -> dict:
    with open(event_path, "r", encoding="utf-8") as f:
        event = json.load(f)

    workflow_run = event.get("workflow_run")
    if not workflow_run:
        print("Erro: nenhuma workflow_run encontrada no evento do GitHub Actions.", file=sys.stderr)
        sys.exit(1)

    return workflow_run


def format_comment(diagnosis: str, run_id: int) -> str:
    return (
        "## 🤖 CI Failure Investigation\n\n"
        f"{diagnosis}\n\n"
        "---\n"
        f"*Gerado automaticamente a partir da run de CI #{run_id}. "
        "Este diagnóstico é um ponto de partida e não substitui a investigação humana.*"
    )


def main():
    env = load_env()
    workflow_run = load_workflow_run(env["GITHUB_EVENT_PATH"])

    if workflow_run.get("conclusion") != "failure":
        print("A run não terminou em falha. Nada a investigar.")
        return

    run_id = workflow_run["id"]
    head_sha = workflow_run["head_sha"]

    owner, repo = env["GITHUB_REPOSITORY"].split("/", 1)
    client = GitHubClient(token=env["GITHUB_TOKEN"], owner=owner, repo=repo)
    agent = CIFailureInvestigator(anthropic_api_key=env["ANTHROPIC_API_KEY"], github_client=client)

    diagnosis = agent.run(run_id)

    if not diagnosis:
        print("Nenhum diagnóstico foi gerado pelo agente.")
        return

    client.post_commit_comment(head_sha, format_comment(diagnosis, run_id))
    print(f"Diagnóstico publicado com sucesso no commit {head_sha}.")


if __name__ == "__main__":
    main()
