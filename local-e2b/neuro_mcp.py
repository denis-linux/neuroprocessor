"""Local Neuroprocessor. Install in existing bench venv:
python -m pip install 'mcp>=1.12,<2' psutil rank-bm25
python neuro_mcp.py --test
python neuro_mcp.py "Show GPU memory"
python neuro_mcp.py --remember "Previous solution ..."
"""
import argparse
import asyncio
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import psutil
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP
from rank_bm25 import BM25Okapi

ROOT = Path.cwd()
DB = Path.home() / ".local/share/neuroprocessor/memory.sqlite"
server = FastMCP("Neuroprocessor", log_level="WARNING")


def command(*args):
    p = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=10)
    if p.returncode:
        raise ValueError(p.stderr[:500] or "Command failed")
    return p.stdout[:3000] or "OK"


@server.tool()
def get_memory() -> str:
    """Free RAM and total RAM. Сколько свободной оперативной памяти ОЗУ оперативки."""
    m = psutil.virtual_memory()
    return f"RAM available {m.available/2**30:.2f} / {m.total/2**30:.2f} GiB"


@server.tool()
def get_disk_usage() -> str:
    """Disk space. Сколько свободного места на диске диск."""
    d = psutil.disk_usage(str(ROOT))
    return f"{ROOT}: free {d.free/2**30:.2f} / {d.total/2**30:.2f} GiB"


@server.tool()
def get_gpu_status() -> str:
    """GPU load and VRAM. Видеокарта загрузка GPU сколько занято видеопамяти."""
    return command("nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                   "--format=csv")


@server.tool()
def get_top_processes() -> str:
    """Top CPU processes. Что нагружает процессор процессы нагрузка CPU."""
    return "\n".join(command("ps", "-eo", "pid,comm,pcpu", "--sort=-pcpu").splitlines()[:11])


@server.tool()
def git_status() -> str:
    """Git status. Изменения репозитория статус git."""
    return command("git", "-c", "core.fsmonitor=false", "--no-optional-locks", "status", "--short", "--branch")


@server.tool()
def git_log() -> str:
    """Recent git commits. Последние коммиты история git."""
    return command("git", "log", "-5", "--oneline", "--no-show-signature")


@server.tool()
def find_file(name: str) -> str:
    """Find file by exact filename in project. Найди файл по имени в проекте."""
    if not name or Path(name).name != name or name.startswith("."):
        raise ValueError("Expected visible filename")
    import os
    hits = []
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
        if name in files:
            hits.append(str((Path(folder)/name).relative_to(ROOT)))
            if len(hits) >= 20:
                break
    return "\n".join(hits) or "No matches"


@server.tool()
def search_memory(query: str) -> str:
    """Search saved notes. Найди предыдущие решения заметки в памяти."""
    if not query.strip() or not DB.exists():
        return "No matches"
    with sqlite3.connect(DB.as_uri()+"?mode=ro", uri=True) as db:
        rows = db.execute("SELECT text FROM notes WHERE instr(text,?) ORDER BY rowid DESC LIMIT 5", (query,))
        return "\n".join(r[0] for r in rows)[:3000] or "No matches"


@server.tool()
def get_uptime() -> str:
    """Uptime. Время работы после загрузки."""
    return command("uptime", "-p")


@server.tool()
def get_load_average() -> str:
    """System load average за 1, 5 и 15 минут."""
    return command("cat", "/proc/loadavg")


@server.tool()
def get_cpu_info() -> str:
    """CPU model, cores and architecture. Модель процессора и ядра."""
    return command("lscpu")


@server.tool()
def get_swap() -> str:
    """Swap usage. Размер и использование подкачки."""
    return command("free", "-h")


@server.tool()
def get_kernel() -> str:
    """Linux kernel release. Версия ядра."""
    return command("uname", "-r")


@server.tool()
def get_os_release() -> str:
    """Linux distribution and release. Дистрибутив и версия ОС."""
    return command("cat", "/etc/os-release")


@server.tool()
def get_hostname() -> str:
    """Local hostname. Имя компьютера."""
    return command("hostname")


@server.tool()
def get_time() -> str:
    """Local time, date and timezone. Местное время и дата."""
    return command("date", "--iso-8601=seconds")


@server.tool()
def get_mounts() -> str:
    """Mounted filesystems and mount points. Точки монтирования."""
    return command("findmnt", "-rn", "-o", "TARGET,FSTYPE")


@server.tool()
def get_block_devices() -> str:
    """Block devices and partitions. Диски и разделы."""
    return command("lsblk", "-o", "NAME,TYPE,SIZE,MODEL")


@server.tool()
def get_disk_io() -> str:
    """Cumulative block device I/O counters. Счётчики чтения и записи дисков."""
    return command("cat", "/proc/diskstats")


@server.tool()
def get_network_io() -> str:
    """Network interface byte and packet counters. Сетевой трафик по интерфейсам."""
    return command("cat", "/proc/net/dev")


@server.tool()
def get_top_memory_processes() -> str:
    """Processes using most RAM. Процессы по потреблению ОЗУ."""
    return "\n".join(command("ps", "-eo", "pid,comm,rss", "--sort=-rss").splitlines()[:11])


@server.tool()
def get_gpu_temperature() -> str:
    """GPU temperature in Celsius. Температура видеокарты."""
    return command("nvidia-smi", "--query-gpu=name,temperature.gpu", "--format=csv")


@server.tool()
def get_gpu_power() -> str:
    """GPU power draw and limit in watts. Потребление и лимит мощности GPU."""
    return command("nvidia-smi", "--query-gpu=name,power.draw,power.limit", "--format=csv")


@server.tool()
def get_gpu_processes() -> str:
    """GPU compute process IDs and VRAM per process. Процессы CUDA."""
    return command("nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv")


def tokens(s):
    return re.findall(r"[^\W_]+", s.lower())


def shortlist(tools, query):
    docs = [tokens(t.name+" "+t.description) for t in tools]
    words = tokens(query)
    if not any(set(words).intersection(doc) for doc in docs):
        return []
    scores = BM25Okapi(docs).get_scores(words)
    return [tools[i] for i in scores.argsort()[::-1] if scores[i] > 0][:5]


def parse(raw, tools):
    match = re.fullmatch(r"<start_function_call>call:(\w+)\{(.*?)\}<end_function_call>(?:<start_function_response>)?(?:<eos>)?", raw.strip())
    if not match or match[1] not in tools:
        raise ValueError("Unknown or malformed tool call")
    name, body = match.groups()
    props = tools[name].inputSchema["properties"]
    if not props and not body:
        return name, {}
    arg = re.fullmatch(r"(\w+):<escape>([^<>]{1,256})<escape>", body)
    if not arg or set(props) != {arg[1]}:
        raise ValueError("Invalid arguments")
    return name, {arg[1]: arg[2]}


def load(device):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    if device == "cpu":
        torch.set_num_threads(4)
    model_id = "google/functiongemma-270m-it"
    tok = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32,
        attn_implementation="eager").to(device).eval()

    @torch.inference_mode()
    def generate(q, selected):
        specs = []
        for t in selected:
            schema = t.inputSchema
            props = {k: {"type":"string", "description":k} for k in schema["properties"]}
            specs.append({"type":"function", "function":{"name":t.name, "description":t.description,
                "parameters":{"type":"object", "properties":props, "required":list(props)}}})
        x = tok.apply_chat_template([
            {"role":"developer","content":"You are a model that can do function calling with the following functions"},
            {"role":"user","content":q}], tools=specs, add_generation_prompt=True,
            tokenize=True, return_dict=True, return_tensors="pt").to(device)
        y = model.generate(**x, do_sample=False, max_new_tokens=64, pad_token_id=tok.eos_token_id)
        return tok.decode(y[0, x["input_ids"].shape[1]:], skip_special_tokens=False)
    return generate


async def run(a):
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve()), "--server"])
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = (await client.list_tools()).tools
        print("MCP:", ", ".join(t.name for t in tools))
        generate = None
        while True:
            if a.test:
                q = "Сколько свободной оперативки?"
            elif a.query:
                q = " ".join(a.query)
            else:
                try:
                    q = input("> ").strip()
                except EOFError:
                    break
                if q in ("exit", "quit"):
                    break
            selected = shortlist(tools, q)
            allowed = {t.name:t for t in selected}
            print("BM25:", ", ".join(allowed))
            if selected:
                if a.test:
                    assert selected[0].name == "get_memory"
                    raw = "<start_function_call>call:get_memory{}<end_function_call>"
                else:
                    generate = generate or load(a.device)
                    raw = generate(q, selected)
                print("Call:", raw)
                try:
                    name, args = parse(raw, allowed)
                    result = await client.call_tool(name, arguments=args)
                    if result.isError:
                        raise ValueError(result.content)
                    print(*(item.text for item in result.content if item.type=="text"), sep="\n")
                except ValueError as exc:
                    if a.test:
                        raise
                    print("Ошибка:", exc)
            else:
                print("Нет совпадений с описаниями инструментов")
            if a.test or a.query:
                break


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--server", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--test", action="store_true", help="MCP smoke test without model")
    p.add_argument("--device", choices=["cpu","cuda"], default="cuda")
    p.add_argument("--remember", help="Manually save a note")
    p.add_argument("query", nargs="*")
    a = p.parse_args()
    if a.server:
        server.run(transport="stdio")
    elif a.remember:
        DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with sqlite3.connect(DB) as db:
            db.execute("CREATE TABLE IF NOT EXISTS notes(text TEXT NOT NULL)")
            db.execute("INSERT INTO notes VALUES (?)", (a.remember,))
        print(DB)
    else:
        asyncio.run(run(a))

