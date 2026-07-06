"""
Motor do agente investigador de falhas de CI.

Este arquivo implementa manualmente o loop ReAct (Reason + Act) do agente,
sem nenhum framework de orquestração (LangChain, AutoGPT, etc). É uma
escolha deliberada: o objetivo é deixar explícito, passo a passo, como o
modelo raciocina, decide chamar ferramentas, recebe os resultados e decide
o próximo passo, até finalmente produzir o diagnóstico da falha de CI.
"""

import json

from anthropic import Anthropic

from tools import TOOLS

MAX_TURNS = 6
MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """\
Você é um engenheiro de confiabilidade sênior, direto e objetivo, responsável por investigar falhas de CI automaticamente.

Seu processo de investigação deve seguir esta ordem:
1. Sempre comece chamando `get_failed_job_logs` para obter o stack trace ou a mensagem de erro exata que causou a falha.
2. Se o log mencionar um arquivo, função ou classe cujo caminho exato você não conhece, use `search_code` para localizá-lo no repositório.
3. Use `get_file_content` para ler o código ao redor da linha que falhou, sempre que precisar confirmar a causa raiz antes de concluir.
4. Foque sua análise em identificar a causa raiz real (não apenas repetir a mensagem de erro): pode ser uma regressão de código, uma dependência quebrada, uma mudança de configuração, um teste flaky, ou um problema de ambiente.
5. Ao finalizar sua investigação, chame `post_diagnosis` UMA ÚNICA VEZ, com o diagnóstico completo em markdown, indicando: a causa raiz identificada, o arquivo/linha relevante (quando aplicável), e uma sugestão objetiva de correção. Se não for possível determinar a causa raiz com as evidências disponíveis, diga isso claramente e liste o que foi investigado.

Seja conciso. Não repita o log inteiro no diagnóstico. Não narre o que você está fazendo — apenas investigue e, ao final, publique o diagnóstico.
"""


class CIFailureInvestigator:
    def __init__(self, anthropic_api_key: str, github_client):
        self.client = Anthropic(api_key=anthropic_api_key)
        self.github_client = github_client
        self.run_id = None
        self.head_sha = None
        self.failed_jobs = []

    def run(self, run_id: int):
        self.run_id = run_id

        workflow_run = self.github_client.get_workflow_run(run_id)
        self.head_sha = workflow_run["head_sha"]

        jobs = self.github_client.list_run_jobs(run_id)
        self.failed_jobs = [job for job in jobs if job.get("conclusion") == "failure"]

        if not self.failed_jobs:
            return None

        job_names = ", ".join(job["name"] for job in self.failed_jobs)
        messages = [
            {
                "role": "user",
                "content": (
                    f"A run de CI #{run_id} falhou nos seguintes jobs: {job_names}. "
                    "Investigue a causa raiz e, ao final, publique o diagnóstico."
                ),
            }
        ]

        for _ in range(MAX_TURNS):
            response = self.client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            messages.append({"role": "assistant", "content": response.content})

            tool_uses = [block for block in response.content if block.type == "tool_use"]

            if not tool_uses:
                return None

            final_diagnosis = None
            tool_results = []

            for tool_use in tool_uses:
                result = self._execute_tool(tool_use.name, tool_use.input)

                if tool_use.name == "post_diagnosis":
                    final_diagnosis = tool_use.input["diagnosis"]

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": result,
                    }
                )

            messages.append({"role": "user", "content": tool_results})

            if final_diagnosis is not None:
                return final_diagnosis

        return None

    def _execute_tool(self, name: str, tool_input: dict) -> str:
        if name == "get_failed_job_logs":
            job_id = tool_input.get("job_id")
            jobs = self.failed_jobs
            if job_id is not None:
                jobs = [job for job in jobs if job["id"] == job_id]

            if not jobs:
                return f"Nenhum job falho encontrado com id {job_id}."

            logs = []
            for job in jobs:
                content = self.github_client.get_job_logs(job["id"])
                logs.append(f"=== Job: {job['name']} (id={job['id']}) ===\n{content}")

            return "\n\n".join(logs)[:15000]

        if name == "search_code":
            results = self.github_client.search_code(tool_input["query"])
            simplified = [
                {"path": item.get("path"), "url": item.get("html_url")}
                for item in results
            ]
            if not simplified:
                return "Nenhum resultado encontrado para essa busca."
            return json.dumps(simplified, ensure_ascii=False)[:5000]

        if name == "get_file_content":
            path = tool_input["path"]
            content = self.github_client.get_file_content(path, ref=self.head_sha)
            if not content:
                return f"Arquivo '{path}' não encontrado ou é um arquivo binário."
            return content[:8000]

        if name == "post_diagnosis":
            return "Diagnóstico recebido e será publicado como comentário no commit."

        return f"Ferramenta desconhecida: {name}"
