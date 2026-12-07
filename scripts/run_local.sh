#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -x ".venv/bin/streamlit" ]]; then
  echo "Ambiente virtual não encontrado. Crie .venv e instale requirements.txt." >&2
  exit 1
fi

: "${FINANCEIRO_PRO_LOCAL_SUPABASE_URL:?Configure a URL do Supabase local (127.0.0.1:54321).}"
: "${FINANCEIRO_PRO_LOCAL_SUPABASE_KEY:?Configure a SERVICE_ROLE_KEY emitida pelo Supabase local.}"

export FINANCEIRO_PRO_ENV=local
exec .venv/bin/streamlit run app.py "$@"
