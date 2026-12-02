# Configuration reference

Every setting is an environment variable (or a line in `.env`, see [Connecting your LLM](llm.md)).

| Variable | Default | Meaning |
| --- | --- | --- |
| `LLM_PROVIDER` | `openai` | The LLM provider: `openai`, `anthropic`, `file`, or one you registered. |
| `LLM_BASE_URL` | empty (api.openai.com) | The OpenAI-compatible endpoint, e.g. `http://localhost:8000/v1`. |
| `LLM_API_KEY` | `OPENAI_API_KEY` | The key of that endpoint. It may stay empty for a custom `LLM_BASE_URL`. |
| `LLM_MODEL` | none (required for `openai` and `anthropic`) | The model name. |
| `LLM_TIMEOUT` | `1800` | Seconds to wait for one answer of the `openai` provider; local models that think can take many minutes per turn. |
| `OPENAI_API_KEY` | none | Used when `LLM_API_KEY` (or, for embeddings, `EMBED_API_KEY`) is empty. |
| `ANTHROPIC_API_KEY` | none | The key for `LLM_PROVIDER=anthropic`. |
| `LLM_ANSWER_FILE` | none (required for `file`) | The answer file for `LLM_PROVIDER=file`. |
| `TRACE_EMBEDDINGS` | `text-embedding-3-small` | Retrieval embeddings: a model name on the embeddings endpoint, `hash` (offline, for tests) or `none` (keyword search only). |
| `EMBED_BASE_URL` | `LLM_BASE_URL` | The OpenAI-compatible endpoint for embeddings. |
| `EMBED_API_KEY` | `LLM_API_KEY` | The key for embeddings. |
| `TRACE_RETRIEVAL_TOKENS` | `12000` | How many tokens of norm text retrieval puts into the prompt. |
| `TRACE_STORAGE` | `runs` (in the working directory) | Where runs, and norm packs uploaded in the web, are stored. |
| `TRACE_PACKS` | `packs` (in the repository) | The bundled norm packs the web offers. |
| `TRACE_WEB_DIST` | `web/dist` (in the repository) | The built web client, which the API serves from its own origin when it exists. |
| `OPA_BIN` | `.tools/opa`, else `opa` on `PATH` | The OPA binary. |
