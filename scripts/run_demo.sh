#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -x ".venv/bin/streamlit" ]]; then
  echo "Ambiente virtual não encontrado. Crie .venv e instale requirements.txt." >&2
  exit 1
fi

if [[ ! -f ".streamlit/secrets.toml" ]]; then
  echo "Arquivo .streamlit/secrets.toml não encontrado." >&2
  echo "Adicione nele o bloco [demo] sem substituir as credenciais de produção." >&2
  exit 1
fi

export FINANCEIRO_PRO_ENV=demo
exec .venv/bin/streamlit run app.py "$@"
