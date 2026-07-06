# CI Failure Investigator

Agente de IA que investiga falhas de CI automaticamente no GitHub, usando a API da Anthropic (Claude) com tool use. O loop do agente é implementado manualmente, seguindo o padrão ReAct (Reason + Act), sem nenhum framework de orquestração como LangChain ou AutoGPT.

Quando uma run de qualquer workflow do repositório termina em falha, este agente é disparado, lê os logs do job que falhou, investiga o código-fonte relacionado ao erro e publica um diagnóstico de causa raiz como comentário no commit responsável.

## Por que sem framework de orquestração

Assim como no [ai-code-review-agent](https://github.com/lEduFranco/ai-code-review-agent), este projeto implementa o loop do agente "na mão" deliberadamente. O objetivo é deixar visível e explícito cada etapa do funcionamento: como o modelo decide chamar uma ferramenta, como o resultado da ferramenta volta para o histórico de mensagens, e como o modelo decide o próximo passo (ou encerra o loop). O loop inteiro cabe em poucas dezenas de linhas em `agent.py`, e pode ser lido e entendido diretamente, sem abstrações escondidas atrás de uma biblioteca.

## Como o loop funciona

1. `main.py` lê o evento `workflow_run` do GitHub Actions e confirma que a conclusão foi `failure`.
2. `CIFailureInvestigator.run()` busca os dados da run (incluindo o `head_sha`, usado para buscar arquivos no commit correto) e lista os jobs que falharam, montando a mensagem inicial com os nomes desses jobs.
3. Inicia um loop de até `MAX_TURNS = 6` iterações. Em cada iteração:
   - Envia para a API da Anthropic o system prompt, as ferramentas disponíveis (`tools.py`) e todo o histórico de mensagens.
   - Adiciona a resposta do modelo ao histórico.
   - Extrai os blocos `tool_use` da resposta. Se não houver nenhum, o loop termina sem diagnóstico.
   - Executa cada ferramenta solicitada (`_execute_tool`). Se a ferramenta for `post_diagnosis`, o conteúdo do diagnóstico é guardado.
   - Monta os `tool_result` correspondentes e os adiciona ao histórico como uma nova mensagem do usuário, fechando o ciclo Reason → Act → Observe.
   - Se um diagnóstico final foi produzido, o loop retorna imediatamente.
4. Se o agente chamar `post_diagnosis`, `main.py` publica um comentário formatado no commit que disparou a run, via `GitHubClient.post_commit_comment()`.

## Estrutura de arquivos

```
ci-failure-investigator/
├── main.py               # Ponto de entrada: lê o evento workflow_run e publica o diagnóstico
├── agent.py              # Loop ReAct do agente (CIFailureInvestigator)
├── tools.py              # Schemas das ferramentas (tool use) expostas ao modelo
├── github_client.py      # Client cru sobre a API REST do GitHub (via requests)
├── requirements.txt
├── .gitignore
└── .github/
    └── workflows/
        └── ci-investigator.yml   # Workflow do GitHub Actions que dispara o agente em runs falhas
```

## Ferramentas disponíveis

- **`get_failed_job_logs`**: busca o log completo de um job que falhou (ou de todos os jobs falhos da run, se nenhum `job_id` for informado). É sempre a primeira ferramenta chamada, para obter o stack trace ou a mensagem de erro exata.
- **`search_code`**: busca por um símbolo, função, classe ou trecho de texto no repositório, usando a busca de código do GitHub. Usada quando o log menciona algo cujo caminho exato do arquivo não é conhecido.
- **`get_file_content`**: busca o conteúdo completo de um arquivo específico no commit que disparou a run. Usada para confirmar a causa raiz observando o código ao redor da linha que falhou.
- **`post_diagnosis`**: publica o diagnóstico final, em markdown, indicando a causa raiz, o arquivo/linha relevante e uma sugestão de correção. Deve ser chamada uma única vez, ao final da investigação.

## Como configurar em um repositório

1. Copie os arquivos deste projeto para a raiz do repositório onde a investigação automática deve rodar (mantendo a pasta `.github/workflows/`).
2. No repositório do GitHub, vá em **Settings → Secrets and variables → Actions** e adicione o secret `ANTHROPIC_API_KEY` com sua chave da API da Anthropic.
3. O `GITHUB_TOKEN` já é fornecido automaticamente pelo GitHub Actions — não é necessário configurá-lo manualmente. O workflow já solicita a permissão `contents: write`, necessária para publicar comentários de commit.
4. Quando qualquer workflow do repositório terminar com falha, o workflow `CI Failure Investigator` será disparado automaticamente e, ao final, um comentário com o diagnóstico aparecerá no commit correspondente.

## Limitações conhecidas

- **Limite de turnos**: o loop do agente é limitado a `MAX_TURNS = 6` iterações. Se o agente não conseguir concluir a investigação e chamar `post_diagnosis` dentro desse limite, nenhum comentário é publicado.
- **Truncamento de conteúdo**: os logs de job são truncados em 15000 caracteres, resultados de busca em 5000 caracteres, e o conteúdo de cada arquivo buscado individualmente em 8000 caracteres, para manter o consumo de tokens sob controle. Em falhas muito extensas (ex: logs enormes de testes), isso pode limitar a profundidade da análise.
- **`GITHUB_TOKEN` em eventos `workflow_run`**: o evento `workflow_run` roda no contexto do branch padrão do repositório, o que é necessário para ter permissão de escrita mesmo quando a run original partiu de um fork — mas também significa que o código do agente executado é sempre o da branch padrão, não o do fork.
- **Complemento, não substituto**: este agente é uma ferramenta de apoio à investigação de falhas de CI. Ele não substitui a investigação humana, especialmente para falhas intermitentes (flaky tests), problemas de infraestrutura externa ou causas que exigem contexto de negócio não presente no código.
