#!/usr/bin/env bash
# Linux NVIDIA CUDA 12.8 / FunctionGemma 270M
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
fi
py=.venv/bin/python
if ! "$py" -c 'import torch; assert torch.version.cuda' 2>/dev/null; then
    "$py" -m pip install --upgrade 'torch==2.8.0+cu128' --index-url https://download.pytorch.org/whl/cu128
fi
"$py" -m pip install 'transformers>=4.57,<5' accelerate
"$py" - <<'PY'
import torch
import transformers
print("PyTorch", torch.__version__, "CUDA", torch.version.cuda, "Transformers", transformers.__version__)
if not torch.cuda.is_available():
    raise SystemExit("CUDA недоступна. Проверьте драйвер через nvidia-smi.")
free, total = torch.cuda.mem_get_info()
print(torch.cuda.get_device_name(), "Свободно МиБ:", free // 2**20)
if free < 1200 * 2**20:
    raise SystemExit("Мало свободной VRAM для FP32. Проверьте процессы в nvidia-smi.")
PY
# Cached models work offline. For gated downloads accept the model terms
# at https://huggingface.co/google/functiongemma-270m-it and use .venv/bin/hf auth login
exec "$py" bench.py --device cuda --fp32
