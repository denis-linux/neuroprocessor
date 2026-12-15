#!/usr/bin/env bash
set -euo pipefail
if [[ $# == 1 ]]; then
  target=$1
  [[ $target != -* && -n $target ]] || exit 2
  tmp=$(ssh "$target" 'mktemp /tmp/e2b.XXXXXXXX')
  [[ $tmp =~ ^/tmp/e2b\.[a-zA-Z0-9]+$ ]] || exit 1
  ssh "$target" "cat > $tmp" < "$0"
  ssh -t "$target" "bash $tmp; rc=\$?; rm -f $tmp; exit \$rc"
  echo 'Open http://127.0.0.1:18080/ after SSH login. Ctrl+C closes the tunnel.'
  exec ssh -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -N -L 127.0.0.1:18080:127.0.0.1:8081 "$target"
fi
[[ $# == 0 && $(uname) == Linux && $EUID != 0 ]] || { echo "Usage: bash $0 [user@host]"; exit 2; }
dir="$HOME/.local/share/neuroprocessor/e2b"
mkdir -p "$dir"
cd "$dir"
exec 9>install.lock
flock -n 9 || exit 1
if ! command -v curl >/dev/null || ! command -v git >/dev/null || ! python3 -c 'import venv,ensurepip' 2>/dev/null; then
  sudo apt-get update
  sudo apt-get install -y curl git python3-venv
fi
raw=https://raw.githubusercontent.com/denis-linux/neuroprocessor/79b6a05276856df3528ba056b9d8f9acc55dfdb8/local-e2b
for p in bench.py neuro_mcp.py gemma_mcp.py; do
  curl -fsSL --retry 3 "$raw/$p" -o "$p.tmp"
  mv "$p.tmp" "$p"
done
[[ -x venv/bin/python ]] || python3 -m venv venv
venv/bin/python -m pip install 'mcp>=1.12,<2' httpx psutil rank-bm25
venv/bin/python neuro_mcp.py --test
api=http://127.0.0.1:8081
ready(){
  curl -fs --max-time 4 "$api/v1/models" | python3 -c 'import json,sys; ids=[x["id"] for x in json.load(sys.stdin)["data"]]; print(ids); sys.exit(not any("gemma-4-e2b-it-q4_k_m" in x.lower() for x in ids))'
}
check_flag(){
  "$1" --help 2>&1 | grep -E -- '--reasoning[ =]' >/dev/null || {
    echo 'Update llama-server to a build supporting --reasoning off'; exit 1;
  }
}
if ready 2>/dev/null; then
  pid=$(systemctl --user show neuro-e2b-8081.service -p MainPID --value 2>/dev/null || true)
  if [[ ! $pid =~ ^[1-9][0-9]*$ ]] || [[ ! -f start-8081.sh ]] || ! grep -q ' --jinja .*--port 8081' start-8081.sh; then
    echo 'External server on 8081. Stop it in its terminal and rerun to apply --reasoning off.'
    exit 1
  fi
  if grep -zFxq -- '--reasoning' "/proc/$pid/cmdline" && python3 -c 'import sys; sys.exit(b"--reasoning\0off\0" not in open(sys.argv[1],"rb").read())' "/proc/$pid/cmdline"; then
    echo 'E2B already running with --reasoning off'
    exit 0
  fi
  check_flag "/proc/$pid/exe"
  sed -i.bak -E 's/ --jinja( --reasoning (auto|on|off))? --host/ --jinja --reasoning off --host/' start-8081.sh
  grep -q -- ' --reasoning off --host' start-8081.sh || exit 1
  systemctl --user restart neuro-e2b-8081
else
if ! python3 - <<'PY'
import socket, time, errno, sys
for attempt in range(16):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", 8081))
            sock.listen(1)
            break
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            if attempt == 15:
                sys.exit("Port 8081 still busy. No process stopped.")
    time.sleep(1)
PY
then
  ss -ltnp 'sport = :8081' || true
  exit 1
fi
file=gemma-4-E2B-it-Q4_K_M.gguf
repo=lmstudio-community/gemma-4-E2B-it-GGUF
sha=71e6e8cb64a76da1a734fb8f6ba389d2784950d9902f5e87244fca0a15190c94
valid(){ [[ -f $1 ]] && echo "$sha  $1" | sha256sum -c -; }
model="$dir/$file"
if valid "$model"; then
  echo "Using verified model: $model"
elif valid "/mnt/fast/AIMODELS/$repo/$file"; then
  model="/mnt/fast/AIMODELS/$repo/$file"
else
  if ! valid "$file.part"; then
    curl -fL --retry 5 -C - "https://huggingface.co/$repo/resolve/main/$file" -o "$file.part"
    valid "$file.part" || { echo "Bad SHA256. Move $PWD/$file.part aside and retry."; exit 1; }
  fi
  mv "$file.part" "$model"
fi
bin=${LLAMA_SERVER_BIN:-}
if [[ -z $bin ]]; then
  mapfile -t hits < <(for p in $(pgrep -u "$(id -u)" -x llama-server || true); do readlink -e "/proc/$p/exe" || true; done | sort -u)
  if (( ${#hits[@]} == 0 )); then
    mapfile -t hits < <({ command -v llama-server || true; find "$HOME" /mnt/fast /mnt/storage /opt /usr/local -name llama-server -type f -executable ! -path "$dir/llama.cpp/*" -print 2>/dev/null; } | while IFS= read -r path; do realpath -e "$path"; done | sort -u)
  fi
  if (( ${#hits[@]} != 1 )); then
    printf 'Select your optimized executable with LLAMA_SERVER_BIN=/absolute/path/to/llama-server. Candidates:\n'
    printf '%s\n' "${hits[@]}"
    exit 1
  fi
  bin=${hits[0]}
fi
[[ -f $bin && -x $bin ]] || { echo "Invalid llama-server executable: $bin"; exit 1; }
bin=$(realpath -e "$bin")
echo "Using installed llama-server: $bin"
check_flag "$bin"
printf '#!/bin/bash\nexec %q -m %q -ngl 99 -c 8192 -t 8 -np 1 --jinja --reasoning off --host 127.0.0.1 --port 8081\n' "$bin" "$model" > start-8081.sh
systemd-run --user --collect --unit=neuro-e2b-8081 /bin/bash "$dir/start-8081.sh"
fi
for i in {1..120}; do
  if curl -fs "$api/health" >/dev/null && ready; then exit 0; fi
  systemctl --user is-active --quiet neuro-e2b-8081 || break
  sleep 1
done
journalctl --user -u neuro-e2b-8081 -n 30 --no-pager
exit 1
