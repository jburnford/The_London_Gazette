#!/bin/bash
#SBATCH --job-name=gazette-fix3
#SBATCH --account=hpc_p_clifford
#SBATCH --gpus-per-node=3g.40gb:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=0-14:00:00
#SBATCH --output=/datastore/JClifford/gazette_ocr/logs/slurm-%j.out
#
# Pass 3 (2026-11-28): pass-2 issues whose pages timed out (OpenAI client 600s default); timeout now 3600s.
# Pass 2 (2026-11-28): issues whose dense table pages still hit the 12,384-token cap; cap raised to 28,000.
# London Gazette fix-up (2026-11-27): OCR the 11 missing/re-downloaded issues and redo the 156 issues
# that had pages stuck at the token cap, with a repetition-penalty retry (fix_patch.py). Output -> chandra2_fix/.
set -e
module load apptainer cuda/12.6

BASE=/datastore/JClifford/gazette_ocr
SIF_FILE="$HOME/projects/def-jic823/containers/vllm-openai-v0.17.0.sif"
MODEL_CACHE="$HOME/projects/def-jic823/models"
PORT=8000
export APPTAINER_TMPDIR="$HOME/.apptainer/tmp"; mkdir -p "$APPTAINER_TMPDIR"
echo "Node $(hostname) job $SLURM_JOB_ID start $(date)"; nvidia-smi --query-gpu=name,memory.total --format=csv

apptainer exec --nv \
    --bind "$MODEL_CACHE:/root/.cache/huggingface" --bind "$HOME:$HOME" \
    --bind /etc/pki:/etc/pki --bind /etc/ssl:/etc/ssl \
    --env HF_HOME=/root/.cache/huggingface --env HF_HUB_OFFLINE=1 \
    "$SIF_FILE" \
    vllm serve datalab-to/chandra-ocr-2 --host 127.0.0.1 --port $PORT \
        --dtype bfloat16 --max-model-len 36000 --max-num-seqs 64 \
        --max-num-batched-tokens 8192 --gpu-memory-utilization 0.90 \
        --enable-prefix-caching --trust-remote-code \
        --mm-processor-kwargs '{"min_pixels": 3136, "max_pixels": 6291456}' \
        --served-model-name chandra > $BASE/logs/vllm-$SLURM_JOB_ID.log 2>&1 &
VLLM_PID=$!
for i in $(seq 1 120); do
  curl -sf http://127.0.0.1:$PORT/v1/models >/dev/null && break
  kill -0 $VLLM_PID 2>/dev/null || { echo "vLLM died"; tail -50 $BASE/logs/vllm-$SLURM_JOB_ID.log; exit 1; }
  sleep 10
done
echo "vLLM ready $(date)"

source "$HOME/chandra_plato/venv/bin/activate"
export VLLM_API_BASE="http://127.0.0.1:$PORT/v1" VLLM_MODEL_NAME=chandra VLLM_API_KEY=EMPTY
export GAZ_RENDER_PROCS=4 GAZ_PDF_DIR=$BASE/pdfs GAZ_OUT_DIR=$BASE/chandra2_fix3 GAZ_REQ_TIMEOUT=3600 MAX_OUTPUT_TOKENS=28000 MAX_VLLM_RETRIES=2 GAZ_REP_PENALTY=1.1 GAZ_LOG_DIR=$BASE/logs
cd $BASE
python -u run_gazette_fix.py --file-workers 4 --issues $BASE/fix3_list.txt >> $BASE/logs/run_fix3.log 2>&1
echo "Driver finished $(date)"
kill $VLLM_PID; wait $VLLM_PID 2>/dev/null || true
