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
