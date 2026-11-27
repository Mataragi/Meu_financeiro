#!/usr/bin/env bash
set -euo pipefail

VERSION="3.2.0"
INSTALL_DIR="${HOME}/.local/bin"
mkdir -p "$INSTALL_DIR"

curl -fsSL https://raw.githubusercontent.com/supabase/cli/main/install \
  | bash -s -- --version "$VERSION" --install-dir "$INSTALL_DIR" --no-modify-path

echo "Supabase CLI $VERSION instalado em $INSTALL_DIR"
echo "Garanta que $INSTALL_DIR esteja no PATH do seu shell."
