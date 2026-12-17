## Gemma 4 E2B Instruct Q4_K_M на Ubuntu с доступом с Mac

[Установщик](install-e2b.sh) запускает текстовый llama-server и готовит [MCP-клиент](local-e2b/gemma_mcp.py). Это отдельный вариант запуска. Исходная документация OpenAgent Tools приведена ниже.

### 1. Подготовка

На сервере нужны Ubuntu с пользовательской сессией systemd, Python 3.10+, SSH и доступ к GitHub, PyPI и Hugging Face. Запускайте от обычного пользователя. Для установки системных пакетов нужен sudo. Для RTX 3050 проверьте `nvidia-smi`. Подойдёт современный llama-server с поддержкой Gemma 4 и CUDA в PATH, ~/llama.cpp/build/bin или ~/llama-upstream/build/bin. Установщик ищет бинарник работающего процесса, затем установленные копии. При нескольких кандидатах задайте LLAMA_SERVER_BIN с абсолютным путём к оптимизированному бинарнику. Автоматическая сборка отключена.

### 2. Запуск с Mac

Замените user@server на логин и IP Ubuntu. При первом подключении сверьте отпечаток SSH. При входе по паролю запрос может повториться. SSH-ключ необязателен.

```bash
curl -fsSL https://raw.githubusercontent.com/denis-linux/neuroprocessor/main/install-e2b.sh -o install-e2b.sh && bash install-e2b.sh user@server
```

После последнего входа откройте http://127.0.0.1:18080/ и оставьте терминал открытым. Ctrl+C закрывает туннель. Для установки прямо на Ubuntu выполните ту же команду без user@server и откройте http://127.0.0.1:8081/ на сервере.

### 3. Что происходит на Ubuntu

1. Скрипт создаёт окружение в ~/.local/share/neuroprocessor/e2b, загружает Python-файлы из фиксированного коммита, устанавливает зависимости и проверяет MCP без модели.
2. Для работающей E2B под управлением neuro-e2b-8081 скрипт проверяет аргументы процесса и при необходимости перезапускает службу с `--reasoning off`. Если сервер запущен вручную, остановите его в исходном терминале и повторите установку.
3. Скрипт проверяет SHA-256 [файла GGUF](https://huggingface.co/lmstudio-community/gemma-4-E2B-it-GGUF/blob/main/gemma-4-E2B-it-Q4_K_M.gguf) в /mnt/fast/AIMODELS/lmstudio-community/gemma-4-E2B-it-GGUF и каталоге установки. Если подходящей копии нет, curl скачивает модель с докачкой через .part. При ошибке контрольной суммы переименуйте повреждённый .part и повторите запуск.
4. Сервер слушает только 127.0.0.1:8081. Используются 8192 токена контекста, 8 потоков, один слот, Jinja, `--reasoning off` и запрос выгрузки 99 слоёв на GPU. Фактическую выгрузку проверьте в журнале.

### 4. Проверка и управление на Ubuntu

```bash
cd ~/.local/share/neuroprocessor/e2b
curl -fsS http://127.0.0.1:8081/v1/models
venv/bin/python gemma_mcp.py "Сколько свободной оперативки?"
venv/bin/python gemma_mcp.py --bench
```

Инструменты доступны через этот CLI. Веб-чат сам по себе их не вызывает. Поиск файлов и Git используют текущий каталог. bench.py относится к отдельному эксперименту FunctionGemma 270M и требует дополнительных библиотек из его заголовка.

Для процесса, созданного установщиком, журнал и остановка доступны отдельно.

```bash
journalctl --user -u neuro-e2b-8081 -n 50 --no-pager
systemctl --user stop neuro-e2b-8081
```

Служба временная и может завершиться после выхода из последней сессии. После перезагрузки повторите `bash install-e2b.sh user@server` на Mac. Если сервер работает, достаточно туннеля.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18080:127.0.0.1:8081 user@server
```

---

# OpenAgent Tools (OATs)

- A repo for those trying to power up small-to-large models with a tool-calling prompt index we're calling the [OpenAgent Tools Protocol (OATs)](https://openagent.tools). Using OATs lets developer and security teams curate supported tools with easy-to-edit json and markdown files.

- OATs is a self-hosted tool-calling approach for agents and humans to align on approved tools.

- The initial use case is moderating multi-agentic tool discovery, guidance, resolution and usage on a filesystem containing 20600+ git repos using over 2.1 TB disk space.

![OpenAgent Tools - Architecture - Intro Tool Calling Pipeline for Powering Up Small AI Models](https://raw.githubusercontent.com/district-solutions/open-agent-tools/refs/heads/main/docs/open-agent-tools-intro-tool-calling-pipeline-for-powering-up-small-ai-models.jpg)

## The Problem

Large language models (LLMs) require expensive GPU infrastructure. This project explores how we enabled **small tool-calling models** like Google's **FunctionGemma (functiongemma-270m-it)** to accurately determine the correct tool, source code, function, and API across many repositories — without needing large GPUs.

## The Idea: A Prompt Index for Small Function-Calling Models

By data-mining leading AI repositories, we started preprocessing the source code across multiple passes. Each pass continues to extract, learn, and compress the source code into structured, indices that a small model can semantically use to match with "similar" prompts to the "best" tools and the underlying source code.

The result is a **fast, high-quality tool-calling approach that hopefully runs on constrained hardware with many plug-and-play tools**.

- We also publish a parquet file to the [OpenAgent Tools dataset on Huggingface](https://huggingface.co/datasets/open-agent-tools/open-tools) that complements the json files in the root repo directory.

- There are over **484,000** tool-calling ready-to-use in this repo. And there are [OATs 141K rows in the 20260508 parquet collected from 234 leading ai-centric/ai-adjacent github repos](https://huggingface.co/datasets/open-agent-tools/open-tools/blob/main/dataset.open-agent-tools.ai-repos.repo-uses.20260508.parquet).

- Reach out if you want to add a new repo!!

### Validated Models

- [google/functiongemma-270m-it](https://huggingface.co/google/functiongemma-270m-it)

### Inference Harness Component Inspiration

- [Google Colab - Full function calling sequence with FunctionGemma](https://colab.research.google.com/github/google-gemma/cookbook/blob/main/docs/functiongemma/full-function-calling-sequence-with-functiongemma.ipynb)
- [HuggingFace Transformers Apply Chat Template with Include Tools](https://github.com/huggingface/transformers/blob/53b92b94ed7e48ff5db11b88a271cb8941c2df9e/src/transformers/processing_utils.py#L1671)
- [HuggingFace FunctionGemma Basic Usage](https://huggingface.co/google/functiongemma-270m-it#basic-usage)
- [HuggingFace Function Calling](https://huggingface.co/docs/hugs/guides/function-calling)
- [HuggingFace Tool Use](https://huggingface.co/docs/transformers/chat_extras)
- [HuggingFace Tool Calling Server](https://github.com/huggingface/transformers/blob/53b92b94ed7e48ff5db11b88a271cb8941c2df9e/docs/source/en/serve-cli/serving.md#tool-calling)
- [HuggingFace Tiny Agent Server](https://github.com/huggingface/transformers/blob/53b92b94ed7e48ff5db11b88a271cb8941c2df9e/docs/source/en/serve-cli/tiny_agents.md)
- [HuggingFace Chat Templating](https://github.com/huggingface/transformers/blob/53b92b94ed7e48ff5db11b88a271cb8941c2df9e/docs/source/en/chat_templating.md)
- [HuggingFace Transformers AutoProcessor](https://github.com/huggingface/transformers/blob/53b92b94ed7e48ff5db11b88a271cb8941c2df9e/src/transformers/models/auto/processing_auto.py#L219)
- [Unsloth FunctionGemma Tutorial](https://unsloth.ai/docs/models/tutorials/functiongemma)
- [Open WebUI Tool Calling](https://docs.openwebui.com/features/extensibility/plugin/tools/)
- [Open WebUI Function Calling](https://docs.openwebui.com/features/extensibility/plugin/functions/)
- [Open WebUI Skills](https://docs.openwebui.com/features/open-terminal/use-cases/advanced-workflows/#what-are-skills)
- [Open WebUI Tool Servers](https://github.com/open-webui/openapi-servers/)
- [LiteLLM Tool Calling](https://docs.litellm.ai/docs/completion/function_call)
- [LiteLLM Completion Function API](https://docs.litellm.ai/completion/input)
- [vLLM Tool Calling SDK](https://docs.vllm.ai/en/stable/features/tool_calling/)
- [vLLM Tool Calling with OpenAI Completion Protocol](https://docs.vllm.ai/en/stable/examples/online_serving/openai_chat_completion_client_with_tools/)
- [vLLM Function Gemma Tool Call Parser](https://docs.vllm.ai/en/stable/features/tool_calling/?h=functiongemma#functiongemma-models-functiongemma)

---

## Architecture Overview

The system has three main components that work together in a pipeline:

Source Repos → CodeWalker (crawl + annotate) → Protocol Compiler (aggregate) creates Index → Setup Tool Calling Pipeline to Use Index → FunctionGemma (infer)

## The Full Pipeline

### Artifacts - Tool Indices

We run this pipeline to manage 3 types of artifacts for the Protocol Index JSON file:

1) per python file aka the ``.py.AGENT.python.tools.json`` file for detailed chunks.
2) per directory aka the ``dir`` file for a detailed summary.
3) per repo aka the ``repo_uses`` file for a reference to the top tool uses and tool prompts for each python file.

### Workflow

1) Crawl & Annotate

    ```
    tool.py -d /path/to/repo
    ```

    → Generates ``.AGENT.python.tools.json`` breadcrumbs for all source

2) Compile Protocol into an Index JSON file

    ```
    compile_protocol_for_dir.py -d /path/to/repo
    ```

    → Aggregates breadcrumbs + AST data into CoderToolManifest
    store the ``AGENT.repo_uses.python.tools.json`` file in a repo base dir: ``.ai/AGENT.repo_uses.python.tools.json`` or in other warm storage options: redis, s3, postgres.

3) Setup Tool Calling Harness to Use Index and Infer with Small Model

    Focused on a fast, cheap, quality harness that can keep all models in memory without downtime. we integrated a lightweight model to "determine the best tool" using BM25. cross-encoder validation supported is available but was not needed at the moment because of the high quality results.

    → BM25 retrieval → sorted results containing the initial list of source files and uses the tool-calling model should try next.

4) Infer with Small Model using similarities how we think about python source code

    ```
    start_harness.py -p "get utc"
    ```

    → BM25 retrieval → FunctionGemma tool selection → tool execution -> done

## Why This Matters

AI Reasons

- **No large GPUs needed:** FunctionGemma 270M runs on consumer hardware.
- **Simple user prompts work:** A query like ``get utc`` matches across all relevant source code spanning hundreds of repositories.
- **Prompt index replaces brute-force search:** Preprocessed semantic breadcrumbs let the model match on compressed, highly-qualified text chunks instead of scanning raw source code.
- **Scalable across repos:** The crawl → compile → infer pipeline works on any python repository.

Human Reasons

- We have 1000s of pre-ai, home-grown command line tools this approach already works with and we wanted to share.
- We wanted to help others build similar solutions.
- We want to hear ways we can make this better.
- We wanted to share how to compile a dataset with a tool-calling segmentation approach.
- Reduce the large cloud models dependencies by recording and curating how self-hosted long-running tool calling chains perform. Capturing this data enables your team to train and finetune your own internal models on preferred tool chain pathways (tool graph efficiency optimization).

---

## Using the Dataset on Hugging Face

We are releasing the index tool calling files and the [open-agent-tools dataset](https://huggingface.co/datasets/open-agent-tools/open-tools) on Hugging Face. You can use the Hugging Face model [google/functiongemma-270m-it](https://huggingface.co/google/functiongemma-270m-it) with the repo-level, directory-level, or source code file in these repos.

The protocol allows you to leverage the small model with:

1. **Repo-level:** Full repository contexts compiled into manifests.
2. **Directory-level:** Specific subdirectories and their associated tools.
3. **File-level:** Individual source code files and their semantic breadcrumbs.

This enables flexible, lightweight function calling without requiring large-scale GPU resources.

authors: Jay Johnson & Kevin Newcomb


## FNA — постоянная функция, сменяемая рабочая память (16.12.2026)
[Каноническая спецификация FNA/1](https://github.com/denis-linux/AGI/blob/main/FUNCTIONAL-NEUROPROCESSOR-ARCHITECTURE.md). Нейропроцессор сохраняет функцию и базовые навыки; изменяется доступный опыт, не веса. LLM2 управляет памятью: KEEP/EVICT/LOAD, выбор источников, детализация, поиск пробелов. Контроллер проверяет права, оригиналы, закреплённые факты и бюджет. EVICT исключает из prompt, не удаляет архив. Недостаток знаний — запрос памяти; недостаток способности — другой специалист в пределах разрешений. Простой поиск и проверенный скрипт сохраняют программный fast path. Проект, не реализованный runtime.

## HSI/1 — компактный смысловой интерфейс нейропроцессора
[Спецификация](https://github.com/denis-linux/AGI/blob/main/SEMANTIC-INTELLIGENCE.md). Кандидат для локального MVP: версионированный словарь концептов, выбор минимальной детализации, прогноз следующего смысла и вызов существующих MCP-инструментов только после проверки схемы и прав. Не меняет обычный токенизатор модели. Измерения не проводились.

## IFA/SLA — локальное исполнение и прогнозирование
[Спецификация](https://github.com/denis-linux/AGI/blob/main/INTELLIGENCE-FIRST-ARCHITECTURE.md): проверенные инструменты и короткие типизированные контракты; измерять время до правильного действия, прогнозировать только при полезности. [AID](https://github.com/denis-linux/AGI/blob/main/ALGORITHMIC-INTELLIGENCE-TRAINING.md) — отдельное исследование обучения. Не реализовано.
