#!/usr/bin/env bash
# =============================================================================
# VARIOSYNC Install Script
# =============================================================================
set -euo pipefail

PYTHON_MIN_MAJOR=3
PYTHON_MIN_MINOR=10

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

ok()   { echo -e "${GREEN}✓${NC} $*"; }
warn() { echo -e "${YELLOW}!${NC} $*"; }
die()  { echo -e "${RED}✗${NC} $*" >&2; exit 1; }

echo "============================================="
echo "  VARIOSYNC Installer"
echo "============================================="
echo ""

# ---------------------------------------------------------------------------
# 1. Locate python3
# ---------------------------------------------------------------------------
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        PYTHON="$cmd"
        break
    fi
done
[[ -z "$PYTHON" ]] && die "Python not found. Install Python ${PYTHON_MIN_MAJOR}.${PYTHON_MIN_MINOR}+ and re-run."

PYTHON_VERSION=$("$PYTHON" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PYTHON_MAJOR=$("$PYTHON" -c "import sys; print(sys.version_info.major)")
PYTHON_MINOR=$("$PYTHON" -c "import sys; print(sys.version_info.minor)")

if [[ "$PYTHON_MAJOR" -lt "$PYTHON_MIN_MAJOR" ]] || \
   [[ "$PYTHON_MAJOR" -eq "$PYTHON_MIN_MAJOR" && "$PYTHON_MINOR" -lt "$PYTHON_MIN_MINOR" ]]; then
    die "Python ${PYTHON_MIN_MAJOR}.${PYTHON_MIN_MINOR}+ required (found ${PYTHON_VERSION})."
fi
ok "Python ${PYTHON_VERSION} found"

# ---------------------------------------------------------------------------
# 2. Virtual environment
# ---------------------------------------------------------------------------
VENV_DIR=".venv"

if [[ ! -d "$VENV_DIR" ]]; then
    echo "Creating virtual environment in ${VENV_DIR}..."
    "$PYTHON" -m venv "$VENV_DIR"
    ok "Virtual environment created"
else
    ok "Virtual environment already exists"
fi

# Activate
# shellcheck disable=SC1091
if [[ -f "${VENV_DIR}/bin/activate" ]]; then
    source "${VENV_DIR}/bin/activate"
elif [[ -f "${VENV_DIR}/Scripts/activate" ]]; then
    # Windows / Git Bash
    source "${VENV_DIR}/Scripts/activate"
else
    die "Could not find venv activation script."
fi
ok "Virtual environment activated"

PIP="${VENV_DIR}/bin/pip"
[[ ! -x "$PIP" ]] && PIP="pip"

# ---------------------------------------------------------------------------
# 3. Upgrade pip
# ---------------------------------------------------------------------------
echo "Upgrading pip..."
"$PIP" install --quiet --upgrade pip wheel setuptools
ok "pip upgraded"

# ---------------------------------------------------------------------------
# 4. Install Python dependencies
# ---------------------------------------------------------------------------
echo "Installing dependencies from requirements.txt..."
"$PIP" install --quiet -r requirements.txt
ok "Dependencies installed"

# ---------------------------------------------------------------------------
# 5. Config file
# ---------------------------------------------------------------------------
if [[ ! -f "config.json" ]]; then
    cp config.example.json config.json
    ok "config.json created from config.example.json — edit it to set credentials"
    warn "Auth defaults are secure (development_mode=false, enforce_payment=true)."
    warn "For local CLI without Supabase, set Authentication.development_mode=true and enforce_payment=false in config.json."
else
    ok "config.json already exists"
fi

# ---------------------------------------------------------------------------
# 6. .env file
# ---------------------------------------------------------------------------
if [[ ! -f ".env" ]]; then
    cp env.example .env
    ok ".env created from env.example — fill in your API keys"
else
    ok ".env already exists"
fi

# ---------------------------------------------------------------------------
# 7. Create data directories
# ---------------------------------------------------------------------------
mkdir -p data data/json data/parquet
ok "Data directories ready"

# ---------------------------------------------------------------------------
# 8. Done
# ---------------------------------------------------------------------------
echo ""
echo "============================================="
ok "VARIOSYNC installation complete!"
echo "============================================="
echo ""
echo "Next steps:"
echo "  1. Edit .env with your API keys (Supabase, S3/Wasabi, Redis, etc.)"
echo "  2. Edit config.json if needed (defaults work for local testing)"
echo "  3. Activate the virtualenv in new shells:"
echo "       source ${VENV_DIR}/bin/activate"
echo "  4. Run the NiceGUI app:"
echo "       python run_nicegui.py"
echo "  5. Or process a file:"
echo "       python main.py --process-file sample_data.json"
echo ""
