"""Run alongside llama-server: python gemma_mcp.py [--bench] [question]"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

API = "http://127.0.0.1:8081/v1"
CASES = [
    ("Сколько свободной оперативки?", "get_memory", ""),
    ("Сколько занято видеопамяти?", "get_gpu_status", ""),
    ("Что нагружает процессор?", "get_top_processes", ""),
    ("Найди файл bench.py", "find_file", "bench.py"),
    ("Show GPU memory", "get_gpu_status", ""),
    ("Git status", "git_status", ""),
]
ARGS = {"find_file": "name", "search_memory": "query"}
NAMES = {"get_memory", "get_disk_usage", "get_gpu_status", "get_top_processes",
         "git_status", "git_log", *ARGS}


async def choose(http, model, tools, question):
    # Constrain the argument at decoding time, then validate locally as well.
    plain = [k for k in tools if k not in ARGS] + ["none"]
    def branch(names, value):
        return {"type":"object", "additionalProperties":False,
                "properties":{"tool":{"type":"string","enum":names}, "value":value},
                "required":["tool","value"]}
    choices = [branch(plain, {"const":""})]
    with_args = [k for k in tools if k in ARGS]
    if with_args:
        choices.append(branch(with_args, {"type":"string","minLength":1,"maxLength":256}))
    schema = {"anyOf":choices}
    catalog = "\n".join(f"{k}: {v.description}" for k,v in tools.items())
    system = ("Choose one tool for the user's request. Return JSON with tool and value. "
              "GPU memory, VRAM and видеопамять always mean get_gpu_status. "
              "get_memory is system RAM only. For find_file use exact filename as value. "
              "For search_memory use search text. Otherwise value must be an empty string. "
              "For greetings, unrelated or unsupported tasks use none.\n"+catalog)
    r = await http.post(API+"/chat/completions", json={
        "model":model, "temperature":0, "max_tokens":256,
        "chat_template_kwargs":{"enable_thinking":False},
        "messages":[{"role":"system","content":system},{"role":"user","content":question}],
        "response_format":{"type":"json_object","schema":schema}})
    if r.is_error:
        raise ValueError(f"HTTP {r.status_code} {r.text[:500]}")
    raw = r.json()["choices"][0]["message"]["content"]
    try:
        return validate(json.loads(raw), tools, question)
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"{exc} | raw={repr(raw)[:500]}") from exc


def validate(data, tools, question):
    name, value = data["tool"], data["value"]
    if name not in NAMES.intersection(tools) and name != "none":
        raise ValueError("Unknown tool")
    if not isinstance(value, str) or len(value)>256 or set(data)!={"tool","value"}:
        raise ValueError("Invalid response")
    if name in ARGS:
        if not value.strip() or value not in question:
            raise ValueError("Argument missing from request")
    elif value:
        raise ValueError("Unexpected argument")
    return name, value


async def run(a):
    async with httpx.AsyncClient(timeout=90, trust_env=False) as http:
        r = await http.get(API+"/models")
        r.raise_for_status()
        model = r.json()["data"][0]["id"]
        print("Model:", model)
        params = StdioServerParameters(command=sys.executable,
            args=[str(Path(__file__).with_name("neuro_mcp.py").resolve()), "--server"])
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            tools = {t.name:t for t in (await client.list_tools()).tools if t.name in NAMES}
            print("MCP:", ", ".join(tools))
            if a.bench:
                hits = 0
                for q, expected, arg in CASES:
                    start = time.perf_counter()
                    try:
                        result = await choose(http, model, tools, q)
                    except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError) as e:
                        print(q, "ERROR", e)
                        continue
                    ok = result == (expected, arg)
                    hits += ok
                    print("OK" if ok else "FAIL", q, result,
                          round(1000*(time.perf_counter()-start)), "ms", flush=True)
                print(f"Routing only: {hits}/{len(CASES)}")
                return
            while True:
                try:
                    q = " ".join(a.query) if a.query else input("> ").strip()
                    if q in ("exit","quit"):
                        return
                    if not q:
                        continue
                    name, value = await choose(http, model, tools, q)
                    if name == "none":
                        print("Нет подходящего инструмента")
                    else:
                        args = {ARGS[name]:value} if name in ARGS else {}
                        print("MCP:", name, args)
                        result = await client.call_tool(name, arguments=args)
                        print("Ошибка MCP" if result.isError else "Результат",
                              *(i.text for i in result.content if i.type=="text"), sep="\n")
                except EOFError:
                    return
                except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError) as e:
                    print("Ошибка:", e)
                if a.query:
                    return


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bench", action="store_true")
    p.add_argument("query", nargs="*")
    try:
        asyncio.run(run(p.parse_args()))
    except httpx.HTTPError as e:
        sys.exit(f"{API}: {e}")

