"""FunctionGemma tool-call benchmark. Run python bench.py --help.
Install torch with CUDA support and transformers>=4.57,<5 in a venv.
Accept Google's terms on Hugging Face and run hf auth login if needed.
"""
import argparse
import gc
import json
import math
import statistics
import time
from pathlib import Path

CASES = [
    ("get_weather", "city", "Paris", "Get the weather in Paris."),
    ("get_time", "city", "Tokyo", "What time is it in Tokyo?"),
    ("open_app", "name", "Firefox", "Open Firefox."),
    ("find_file", "name", "report.pdf", "Find the file report.pdf."),
]
TOOLS = [{"type": "function", "function": {
    "name": name, "description": name.replace("_", " "),
    "parameters": {"type": "object", "required": [key],
                   "properties": {key: {"type": "string", "description": key}}}
}} for name, key, *_ in CASES]


def summarize(rows):
    ms = sorted(r["ms"] for r in rows)
    return dict(p50_ms=statistics.median(ms), p95_ms=ms[math.ceil(.95*len(ms))-1],
                tokens_s=1000*sum(r["tokens"] for r in rows)/sum(ms),
                requests_s=1000*len(rows)/sum(ms),
                matches=sum(r["match"] for r in rows))


def run(device, args, tokenizer, prompts):
    import torch
    from transformers import AutoModelForCausalLM
    gpu = device == "cuda"
    dtype = torch.float16 if gpu and not args.fp32 else torch.float32
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=dtype, attn_implementation="eager").to(device).eval()
    inputs = [x.to(device) for x in prompts]
    sync = torch.cuda.synchronize if gpu else lambda: None
    hardware = torch.cuda.get_device_name() if gpu else f"CPU ({args.threads} threads)"
    print(hardware, dtype, flush=True)
    rows = []
    with torch.inference_mode():
        for i in range(-1, args.repeat):
            if gpu and i == 0:
                torch.cuda.reset_peak_memory_stats()
            for x, (name, key, value, query) in zip(inputs, CASES):
                sync()
                start = time.perf_counter()
                out = model.generate(**x, do_sample=False, num_beams=1,
                                     use_cache=True, max_new_tokens=64)
                sync()
                ms = (time.perf_counter()-start)*1000
                ids = out[0, x["input_ids"].shape[1]:].tolist()
                del out
                if i < 0:
                    continue
                answer = tokenizer.decode(ids, skip_special_tokens=False)
                match = "call:"+name+"{" in answer and key+":" in answer and value in answer
                if i == 0:
                    print(query, "=>", answer, flush=True)
                rows.append(dict(query=query, ms=ms, tokens=len(ids),
                                 answer=answer, match=match))
    summary = summarize(rows)
    if gpu:
        summary["peak_allocated_MiB"] = torch.cuda.max_memory_allocated()/2**20
    print(device, {k: round(v, 2) for k,v in summary.items()}, flush=True)
    return dict(hardware=hardware, dtype=str(dtype), summary=summary, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["cpu","cuda","both"], default="both")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=10, help="cycles of four queries")
    parser.add_argument("--fp32", action="store_true", help="use FP32 on CUDA too")
    parser.add_argument("--model", default="google/functiongemma-270m-it")
    args = parser.parse_args()
    if min(args.repeat, args.threads) < 1:
        parser.error("threads and repeat must be positive")
    import torch
    import transformers
    torch.set_num_threads(args.threads)
    devices = ["cpu","cuda"] if args.device == "both" else [args.device]
    if "cuda" in devices and not torch.cuda.is_available():
        parser.error(f"CUDA unavailable (torch {torch.__version__}, CUDA build {torch.version.cuda}). Check nvidia-smi and torch installation.")
    tok = transformers.AutoTokenizer.from_pretrained(args.model)
    prompts = [tok.apply_chat_template([
        {"role":"developer","content":"You are a model that can do function calling with the following functions"},
        {"role":"user","content":q}], tools=TOOLS, add_generation_prompt=True,
        tokenize=True, return_dict=True, return_tensors="pt") for *_, q in CASES]
    report = dict(options=vars(args), torch=torch.__version__, transformers=transformers.__version__,
                  cuda=torch.version.cuda)
    path = Path(f"bench-{time.time_ns()}.json")
    for d in devices:
        report[d] = run(d, args, tok, prompts)
        gc.collect()
        path.write_text(json.dumps(report, indent=2))
        print(path.resolve())
    if len(devices)==2:
        a,b = report["cpu"], report["cuda"]
        ratio = a["summary"]["p50_ms"]/b["summary"]["p50_ms"]
        same = sum(x["answer"]==y["answer"] for x,y in zip(a["rows"],b["rows"]))
        print(f"CPU p50 / CUDA p50 = {ratio:.2f}x | identical outputs {same}/{len(a['rows'])}")
        if same != len(a["rows"]):
            print("Outputs differ. Compare lengths and matches before interpreting speed.")


if __name__ == "__main__":
    main()

