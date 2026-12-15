#!/usr/bin/env bash
set -euo pipefail
root=${ATTENTION_HOME:-"$HOME/.local/share/neuroprocessor/attention-rfc9110-v1"}
mkdir -p "$root"
cd "$root"
exec 9>.bench.lock
flock -n 9 || { echo "Bench already running"; exit 1; }
export ONNXRUNTIME_NODE_INSTALL=skip
export QMD_FORCE_CPU=1 QMD_LLAMA_GPU=false RAG_DEVICE=cpu CUDA_VISIBLE_DEVICES="" NODE_LLAMA_CPP_GPU=false
export XDG_CACHE_HOME="$PWD/cache" XDG_CONFIG_HOME="$PWD/config" QMD_CONFIG_DIR="$PWD/config/qmd"
export BASE_DIR="$PWD/corpus" DB_PATH="$PWD/rag-index" CACHE_DIR="$PWD/cache/rag"
mkdir -p "$BASE_DIR" "$XDG_CACHE_HOME" "$QMD_CONFIG_DIR"
if ! node -e 'let [a,b,c]=process.versions.node.split(".").map(Number);process.exit(!(a===24 && (b>22 || b===22 && c>=1)))' 2>/dev/null || ! command -v npm >/dev/null; then
  case $(uname -m) in x86_64) arch=x64;; aarch64) arch=arm64;; *) exit 2;; esac
  pkg=node-v24.22.1-linux-$arch
  if [[ ! -x "$pkg/bin/node" ]]; then
    url=https://nodejs.org/dist/v24.22.1
    curl -fsSL --retry 3 "$url/$pkg.tar.xz" -o "$pkg.tar.xz"
    curl -fsSL --retry 3 "$url/SHASUMS256.txt" -o node-sha.txt
    grep "  $pkg.tar.xz$" node-sha.txt | sha256sum -c -
    tar xf "$pkg.tar.xz"
  fi
  export PATH="$PWD/$pkg/bin:$PATH"
fi
mkdir -p engines
npm install --prefix engines --no-audit --no-fund @tobilu/qmd@2.9.0 mcp-local-rag@0.24.0
export PATH="$PWD/engines/node_modules/.bin:$PATH"
if [[ ! -f rfc9110.txt ]]; then
  curl -fsSL --retry 3 https://www.rfc-editor.org/rfc/rfc9110.txt -o rfc9110.part
  echo '21c1cdce6ab0e5509b04d84a28000836c7a087cf786efe6f04877ebfff47232a  rfc9110.part' | sha256sum -c -
  mv rfc9110.part rfc9110.txt
fi
echo '21c1cdce6ab0e5509b04d84a28000836c7a087cf786efe6f04877ebfff47232a  rfc9110.txt' | sha256sum -c -
python3 -u - <<'PY'
import json, re, statistics, subprocess, time
from pathlib import Path
src=Path('rfc9110.txt').read_text()
headers=list(re.finditer(r'^(\d+(?:\.\d+)*)\.  (\S[^\n]*)$',src,re.M))
for i,h in enumerate(headers):
    end=headers[i+1].start() if i+1<len(headers) else len(src)
    Path('corpus',h[1]+'.md').write_text('# '+h[2]+'\n\n'+src[h.end():end].strip()+'\n')
cases=[
 ('What request method fetches just the headers?', '9.3.2'),
 ('Как запросить заголовки без тела ответа?', '9.3.2'),
 ('Which HTTP method establishes a tunnel?', '9.3.6'),
 ('Какой метод создаёт туннель к серверу?', '9.3.6'),
 ('307 Temporary Redirect','15.4.8'),
 ('Which status says the server permanently removed a resource?', '15.5.11'),
 ('Какой код означает, что ресурс окончательно удалён?', '15.5.11'),
 ('416 Range Not Satisfiable','15.5.17'),
 ('What response means the upstream server timed out?', '15.6.5'),
 ('Какой ответ означает таймаут вышестоящего сервера?', '15.6.5'),
 ('Which header carries an entity tag?', '8.8.3'),
 ('What method reports available communication options?', '9.3.7')]
assert all(Path('corpus',gold+'.md').exists() for _,gold in cases)
out=Path('results');out.mkdir(exist_ok=True)
summary={}
def run(args, capture=False):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE if capture else None,text=True).stdout
for name in ['rag','qmd-bm25','qmd']:
    start=time.monotonic()
    try:
        if name=='rag':
            run(['mcp-local-rag','sync',str(Path('corpus').resolve())])
        else:
            marker=Path('.qmd-collection-v1')
            if not marker.exists():
                run(['qmd','collection','add',str(Path('corpus').resolve()),'--name','rfc9110'])
                marker.touch()
            run(['qmd','update'])
            if name=='qmd': run(['qmd','embed'])
        idx=time.monotonic()-start
        rows=[]
        for i,(query,gold) in enumerate(cases,1):
            args=['mcp-local-rag','query','--limit','3',query] if name=='rag' else ['qmd','search' if name=='qmd-bm25' else 'query',query,'--json','-n','3','-c','rfc9110']
            print(name,i,query,flush=True)
            t=time.monotonic()
            raw=json.loads(run(args,True))
            ms=round((time.monotonic()-t)*1000)
            if not isinstance(raw,list): raise ValueError('Expected JSON result array')
            hits=raw[:3]
            key='filePath' if name=='rag' else 'file'
            body='text' if name=='rag' else 'snippet'
            ids=[Path(x[key]).stem for x in hits]
            rank=ids.index(gold)+1 if gold in ids else 0
            rows.append(dict(query=query,gold=gold,rank=rank,ms=ms,chars=sum(len(x[body]) for x in hits),hits=hits))
            (out/(name+'.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
        summary[name]=dict(top1=sum(r['rank']==1 for r in rows),top3=sum(bool(r['rank']) for r in rows),total=len(rows),median_cli_ms=statistics.median(r['ms'] for r in rows),mean_chars=round(statistics.mean(r['chars'] for r in rows)),index_this_run_s=round(idx,1))
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as e:
        summary[name]={'error':str(e)}
    print(name,summary[name],flush=True)
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
print('Results:',out.resolve())
if any('error' in s for s in summary.values()): raise SystemExit(1)
quality=lambda row: (row['top3'],row['top1'])
best=max(quality(row) for row in summary.values())
leaders=[name for name,row in summary.items() if quality(row)==best]
print('Best section retrieval (top3, then top1):', ' = '.join(leaders))
print('Lowest median CLI latency:', min(summary,key=lambda name:summary[name]['median_cli_ms']))
PY
