"""
Schemas das ferramentas (tool use) expostas ao modelo, no formato esperado
pela API da Anthropic.
"""

TOOLS = [
    {
        "name": "get_failed_job_logs",
        "description": (
            "Busca o log completo de um job que falhou na run de CI. Use "
            "esta ferramenta PRIMEIRO, sempre, para obter o stack trace ou "
            "a mensagem de erro exata que causou a falha. Se nenhum "
            "job_id for informado, retorna os logs de todos os jobs que "
            "falharam na run."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "job_id": {
                    "type": "integer",
                    "description": (
                        "ID do job específico a investigar. Opcional — "
                        "omita para buscar os logs de todos os jobs "
                        "falhos da run."
                    ),
                }
            },
        },
    },
    {
        "name": "search_code",
        "description": (
            "Busca por um trecho de código, nome de função, classe ou "
            "símbolo no repositório, usando a busca de código do GitHub. "
            "Use esta ferramenta quando o stack trace mencionar um símbolo "
            "ou arquivo cujo caminho exato você não conhece, para localizar "
            "onde ele está definido no repositório."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Termo de busca: nome de função, classe, string do erro, etc.",
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_file_content",
        "description": (
            "Busca o conteúdo completo de um arquivo específico no commit "
            "que disparou a run de CI. Use esta ferramenta quando já "
            "souber o caminho do arquivo (pelo stack trace ou por "
            "search_code) e precisar ver o código ao redor da linha que "
            "falhou para entender a causa raiz."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Caminho completo do arquivo dentro do repositório.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "post_diagnosis",
        "description": (
            "Publica o diagnóstico final da falha de CI. Use esta "
            "ferramenta UMA ÚNICA VEZ, ao final da investigação, quando já "
            "tiver identificado a causa raiz (ou concluído que não foi "
            "possível determiná-la com as evidências disponíveis). O "
            "diagnóstico deve estar em markdown, indicando a causa raiz, o "
            "arquivo/linha relevante e uma sugestão objetiva de correção."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "diagnosis": {
                    "type": "string",
                    "description": "Diagnóstico final da falha, em markdown.",
                }
            },
            "required": ["diagnosis"],
        },
    },
]
