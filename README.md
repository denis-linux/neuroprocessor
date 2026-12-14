# Neuroprocessor

**Learn once. Execute repeatedly.**

Neuroprocessor is an experimental architecture for an AI system that learns how to avoid repeated neural inference. Instead of storing only answers, it aims to turn successful solutions into executable programs.

The first implementation is a copy of [Linux Agent](https://github.com/denis-linux/linux-agent), snapshot [957e733](https://github.com/denis-linux/linux-agent/commit/957e7334c36dac6ff51424c7b57eff422e4f5c48). Linux is the initial experimental environment, not the intended limit of the architecture.

## How it works

The central research question: after solving a task for the first time, can the system solve the next instance without running the neural network again?

### Step 1 — Receive a task

The user describes an operation in natural language. The initial implementation accepts Linux tasks through a terminal command.

### Step 2 — Check executable memory

A dispatcher checks whether a suitable tool already exists. In the current prototype, routing uses explicit command patterns. The future universal dispatcher should identify task type, parameters and applicability conditions.

### Step 3 — Execute a known operation

If a matching tool is available, run its Python code on current inputs. Do not reuse stale answers. No model request is necessary for the supported direct routes.

### Step 4 — Solve an unfamiliar operation

For the supported synthesis experiment, the model generates Python source. In experimental general shell mode, it instead generates Bash scripts, receives actual command output and can revise its approach. General shell tasks do not yet automatically become reusable tools.

### Step 5 — Ask how to avoid repeating inference

The intended universal learning stage extracts the reusable operation from the solution, separates variable inputs from fixed logic, defines a tool interface and identifies its preconditions. This stage is currently implemented only as a narrow temperature conversion experiment, not a general post-task compiler.

### Step 6 — Verify the candidate

Check syntax, allowed operations and independent test cases. Reject failing candidates and return feedback to the model. The current temperature experiment checks an AST and three fixtures; this is not a general security sandbox or proof of correctness.

### Step 7 — Store the learned operation

Save a passing tool in executable memory. Store concise procedures and observed error lessons separately. A future registry will record input types, permissions, verification evidence and version information.

### Step 8 — Reuse or fall back

On subsequent supported requests, execute the stored program with fresh inputs. If the operation is not applicable or fails verification, the intended architecture falls back to reasoning and revalidation rather than blindly trusting memory.

```text
Task
  |
  v
Tool dispatcher ---- known tool ---> Execute ---> Result
  |
  | unfamiliar task
  v
Neural reasoning ---> Candidate solution
  |
  v
Extract reusable operation (research goal)
  |
  v
Independent verification
  | pass                 | fail
  v                      v
Executable memory       Revise or reject
```

## What is learned?

Procedural knowledge: how to perform an operation, not just what answer was returned. The neural model acts as a reasoning and code-generation component; ordinary programs execute learned operations. Model weights remain unchanged. This is external procedural learning, not conventional fine-tuning.

## First experimental result

On a Xeon E5-2697 v4 / RTX 3050 system, the Linux Agent predecessor generated a CPU temperature conversion function in about three seconds, passed three fixture tests and reused the saved function on the second request without inference. Disk and RAM tools were prewritten. The sensor collector was also prewritten. These results establish a narrow proof of concept, not universal autonomous learning.

## Next research stage

Generalize the tool registry beyond Linux, support typed parameters, independent task-specific tests, permission isolation, safe tool updates and reliable fallback. Measure task success, inference calls avoided, latency and resource consumption on unseen tasks. The copied implementation retains the Linux Agent command and memory paths until the universal architecture is developed.


## Next development milestone — MCP-backed procedural knowledge

**Planned architecture, not yet implemented.** Replace direct agent-managed memory files with a dedicated knowledge service exposed through Model Context Protocol (MCP). MCP is the interface, not the database itself. The storage engine, semantic retrieval implementation and deployment model will be selected later.

### Request lifecycle

1. Receive a natural-language request and identify the intended operation and relevant parameters.
2. Query the knowledge service through MCP for previously learned operations, instructions, tools and error lessons. Use fast semantic retrieval rather than asking the model to scan memory files. Return relevant records and their applicability conditions.
3. If a suitable verified Python tool exists, execute it with fresh inputs. Preserve a direct execution path without neural inference where routing permits.
4. If a relevant instruction exists, return the previously learned procedure to the agent and use it to complete the request. An instruction may still require model reasoning; do not confuse instruction reuse with inference-free tool execution.
5. If knowledge is missing or inapplicable, solve the task using the model and available execution mechanisms.
6. After execution, assess the actual result and determine whether the task produced new reusable knowledge: a new procedure, command, Python tool, correction or error lesson.
7. Submit the new or improved knowledge through MCP. Validate it, check for duplicates and conflicts, and save it as a new or updated record. Unverified candidates must not become trusted executable knowledge automatically.
8. On the next semantically similar request, retrieve the stored procedure or tool rather than rediscovering the solution. If reuse fails, fall back to reasoning and submit a verified correction.

### Knowledge and executable tools

The service should manage two complementary kinds of procedural knowledge:

- **Instructions:** searchable task descriptions, parameterized steps, commands, prerequisites, expected results and error lessons.
- **Tools:** searchable descriptions of reusable Python programs written by the agent, their source or artifact reference, input/output schemas, applicability conditions, permissions, versions and verification evidence.

The agent should be able to discover a tool semantically, retrieve its interface and invoke it through a controlled execution path. New tools should be tested independently before activation. Existing tools should be updated with version history and rollback support. Semantic similarity alone must not authorize execution; validate parameters, permissions and preconditions.

### Proposed MCP operations (conceptual)

| Operation | Purpose |
| --- | --- |
| `search_knowledge` | Find relevant instructions, tools and lessons by meaning. |
| `get_instruction` | Return the stored procedure and applicability conditions. |
| `get_tool` | Return a tool's interface, version and verification metadata. |
| `execute_tool` | Invoke an approved tool with validated fresh inputs. |
| `submit_learning` | Submit new procedures, tools or corrections for validation and storage. |

These names are illustrative, not a finalized API. The execution service may be separate from the knowledge store. The agent should no longer need to manage knowledge files directly.

### Research and acceptance criteria

- Demonstrate a new task being solved, verified, stored via MCP and reused on a differently worded request.
- Demonstrate both instruction reuse and automatically generated Python tool reuse.
- Measure semantic retrieval latency, task success, incorrect matches, inference calls avoided and end-to-end latency.
- Verify that failed tasks and unsafe or untested tools do not enter trusted memory.
- Preserve existing working functionality while migrating the memory layer.

This is external procedural learning: the system accumulates reusable capabilities without changing model weights. The immediate milestone is to document this architecture; implementation choices and experiments follow separately.

## Current implementation and installation

## Memory

```text
~/linux-agent/
  AGENTS.md       General rules
  tools/          Reusable Python programs
  instructions/   Short step-by-step recipes
  errors/         Lessons from observed mistakes
```

## Install

Linux, Python 3.9+, Git, Bash and standard GNU utilities. No pip dependencies.

```bash
git clone https://github.com/denis-linux/linux-agent.git
cd linux-agent
bash install.sh
export PATH="$HOME/.local/bin:$PATH"
```

The installer checks syntax and runs offline tests. It does not download model weights or install inference servers.

## Backends

HTTP REST with OpenAI-compatible streaming Chat Completions (SSE), not gRPC.

### Local llama.cpp

Install llama.cpp separately and obtain a compatible GGUF model. Start in another terminal:

```bash
llama-server -m /path/to/model.gguf --alias qwen --host 127.0.0.1 --port 8095 -c 8192 -ngl 0 --jinja
```

CPU-only is the portable starting point. Configure GPU offload for your hardware.

```bash
export LINUX_AGENT_BASE_URL=http://127.0.0.1:8095/v1
export LINUX_AGENT_MODEL=qwen
linux-agent "Проверь температуру процессора"
```

Optional automatic local launch: set LINUX_AGENT_GGUF to the model path, LINUX_AGENT_LLAMA_SERVER to the executable, and LINUX_AGENT_LLAMA_ARGS to runtime flags. Requires the default loopback URL.

### Other local servers (e.g. Ollama)

Start your server and download the desired model separately.

```bash
unset LINUX_AGENT_GGUF
export LINUX_AGENT_BASE_URL=http://127.0.0.1:11434/v1
export LINUX_AGENT_MODEL=qwen3:4b
linux-agent "Проверь температуру процессора"
```

### External API

```bash
unset LINUX_AGENT_GGUF
export LINUX_AGENT_BASE_URL=https://api.openai.com/v1
export LINUX_AGENT_MODEL=gpt-4.1-mini
read -rsp 'API key: ' LINUX_AGENT_API_KEY; echo
export LINUX_AGENT_API_KEY
linux-agent "Проверь температуру процессора"
```

Use a model available to your account supporting streaming Chat Completions and the request parameters. Other compatible providers use their own URL, model and key. Never commit API keys. Remote providers may charge and receive task text, selected memory and terminal output. Non-compatible native APIs need adapters. Alternative backends are configurable but not integration-tested yet.

## Experimental general shell mode

Unknown tasks are rejected by default. On an isolated disposable test machine:

```bash
LINUX_AGENT_ALLOW_SHELL=1 linux-agent "Покажи версию ядра Linux"
```

The model generates Bash, the runner checks syntax, executes commands, feeds output back and retries within a bounded loop. **Not sandboxed:** arbitrary commands run with your user's permissions, including existing noninteractive sudo permissions. Do not run as root, grant broad NOPASSWD access or use production systems or sensitive data. Exit code zero does not establish task success. Logs may contain secrets. Restricted temperature AST validation is not a general-purpose sandbox.

## Development

The goal is a model-independent Linux agent that gradually turns new tasks into verified, parameterized programs. General tool synthesis, independent verification, isolation and cross-provider integration tests are next steps.

Run offline tests: `python3 -m unittest -v test_agent`.

Author: Denis Konovalov. Developed with AI assistance.

## Experimental MCP memory prototype

Run from the repository checkout (Python 3.10+):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-mcp.txt
LINUX_AGENT_MCP=1 LINUX_AGENT_ALLOW_SHELL=1 .venv/bin/python linux_agent.py "Покажи версию ядра Linux"
.venv/bin/python memory_server.py list
.venv/bin/python memory_server.py approve RECORD_ID
```

Use shell mode only on an isolated disposable machine. The first semantic request downloads a multilingual MiniLM model. MCP mode retrieves approved instructions and errors and submits candidate instructions after shell execution. Review candidates before approval: exit code zero alone is not independent verification. Existing direct Python tools and error writing still use legacy files; arbitrary tool synthesis, tool execution through MCP, automatic verification and a persistent MCP session are not implemented. The current stdio client starts a server per request, so model initialization overhead is expected. Both repositories share the default database path; override AGENT_MEMORY_DB to isolate them. The standard installer still installs the legacy standalone agent; use the checkout commands above for MCP mode. Integration tests have not yet been run.
