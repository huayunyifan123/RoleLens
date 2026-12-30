# RoleLens

[中文](README.md) · [Watch the browser demo](demo.mp4) · [CI reports](https://github.com/huayunyifan123/RoleLens/actions/workflows/semantic.yml)

Compare a job description with résumé evidence, rehearse interview questions and ground a sample answer in a saved project. The interface is in Chinese and includes fictional examples.

## Run locally

For a quick offline tour, download the repository and open `index.html`. For the authenticated workflow, install Docker Compose v2 and run the following from the repository root in a POSIX shell.

```sh
export USE_OLLAMA=1
docker compose --profile ai up -d --build --wait
docker compose --profile ai exec ollama ollama pull qwen2.5:1.5b
docker compose exec app cat /data/accounts.json
```

Keep the final command's output private. Open http://127.0.0.1:8787 and sign in. Open 模拟面试 → 项目知识库, import a file and save it to the account. Follow 智能工作流 to ask about the project. The workspace uses BM25. Optional neural ranking is available on the interview page. Stop with `docker compose --profile ai down`. Volumes persist. For an extract-only session without Ollama, unset USE_OLLAMA and use `docker compose up -d --build --wait`.

## Architecture

![Local request and review flow](architecture.svg)

FastAPI scopes storage and Redis keys to the authenticated account. A short-lived JWT authorizes the SSE stream. LangGraph retrieves context, streams a provisional draft and runs an MCP evidence check plus model review. A flagged draft gets one extractive correction and a second rule check. If that fails the workflow abstains. Selected transient model errors get at most two retries. A quoted sentence may still be irrelevant.

The default deployment targets a trusted local machine. Keep the ports private. Only administrators should view account secrets. Documents and indexes can persist after a page reset. See [deployment details](TEAM.md) for roles, volumes and monitoring.

## Reproduce the evaluation

1. Use Python 3.12. Install CPU PyTorch and the dependencies in `semantic-requirements.txt` following [the setup guide](SEMANTIC.md). Run `python semantic.py --prepare`.
2. Run `python semantic_zh.py` for [108 Chinese queries](zh108.json). Hit rates and MRR use the 96 answerable questions. Empty counts the 12 negative queries with no returned result. Run `python semantic_eval.py` with Node.js available for the original 36 cases.
3. See [the workflow](.github/workflows/semantic.yml) for Docker checks and RAGAS. Three synthetic English questions are scored twice, once on the draft and once on the final text without citation labels. Check the model/extract breakdown before interpreting any improvement. These samples do not estimate real-world accuracy.

## License

[MIT](LICENSE). Model weights and third-party dependencies have their own terms.
