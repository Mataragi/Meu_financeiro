#!/usr/bin/env bash
set -euo pipefail

PROJECT_NAME="financeiro-pro-demo"
PROJECT_REF="rikafinyvhivkilnsyxf"
ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v supabase >/dev/null 2>&1; then
  echo "Supabase CLI não encontrado. Execute ./scripts/install_supabase_cli.sh e ajuste o PATH." >&2
  exit 1
fi

CLI_VERSION="$(supabase --version)"
if [[ "$CLI_VERSION" != "3.2.0" ]]; then
  echo "Este script foi validado com Supabase CLI 3.2.0 (encontrado: $CLI_VERSION)." >&2
  echo "Execute ./scripts/install_supabase_cli.sh e ajuste o PATH." >&2
  exit 1
fi

echo
echo "ALVO FIXO: $PROJECT_NAME"
echo "PROJECT REF: $PROJECT_REF"
echo "Este script não aceita outro projeto como destino."
read -r -p "Digite o PROJECT REF completo para continuar: " confirm_ref
if [[ "$confirm_ref" != "$PROJECT_REF" ]]; then
  echo "Confirmação não corresponde ao projeto demo. Implantação cancelada." >&2
  exit 1
fi

echo
echo "Plano de migrations:"
supabase db push --remote="$PROJECT_REF" --dry-run --skip-vault --include-seed

echo
read -r -p "Digite APLICAR DEMO para enviar migrations e seed fictício: " confirm_apply
if [[ "$confirm_apply" != "APLICAR DEMO" ]]; then
  echo "Implantação cancelada. Nenhuma alteração remota foi aplicada."
  exit 0
fi

supabase db push --remote="$PROJECT_REF" --skip-vault --include-seed --yes

supabase db query --remote="$PROJECT_REF" --read-only \
  "select 'transacoes' as tabela, count(*) as registros from public.transacoes
   union all select 'recorrencias', count(*) from public.recorrencias
   union all select 'dividas_informais', count(*) from public.dividas_informais
   union all select 'configuracao_disponibilidade', count(*) from public.configuracao_disponibilidade"

echo
echo "Schema e seed de demonstração aplicados e verificados em $PROJECT_NAME ($PROJECT_REF)."
