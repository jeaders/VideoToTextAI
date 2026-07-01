#!/bin/bash
# Script di avvio robusto per Video Transcriber
# Gestisce: PEP 668, venv corrotti, pip mancante, dipendenze sistema

set +e  # Non usciamo subito sugli errori, li gestiamo

# Colori
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

info()    { echo -e "${BLUE}[INFO]${NC} $*"; }
success() { echo -e "${GREEN}[OK]${NC} $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
error()   { echo -e "${RED}[ERR]${NC} $*"; }

echo "==================================="
echo "  Video Transcriber - Setup"
echo "==================================="

cd "$(dirname "$0")"

# === 1. Verifica Python ===
info "[1/6] Verifica Python..."
if ! command -v python3 &> /dev/null; then
    error "python3 non trovato!"
    exit 1
fi
PYTHON_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
success "Python $PYTHON_VERSION trovato"

# === 2. Verifica/Crea virtualenv funzionante ===
info "[2/6] Preparazione ambiente virtuale..."

# Rimuovi venv esistente se non funzionante
if [ -d "venv" ]; then
    if [ ! -f "venv/bin/activate" ] || [ ! -x "venv/bin/pip" ]; then
        warn "venv esistente non funzionante, lo rimuovo..."
        rm -rf venv
    fi
fi

# Crea nuovo venv se necessario
if [ ! -d "venv" ]; then
    info "Creazione venv..."
    if python3 -m venv venv 2>/tmp/venv_err.log; then
        if [ ! -f "venv/bin/activate" ]; then
            error "venv creato ma manca activate. Errore:"
            cat /tmp/venv_err.log
            exit 1
        fi
        success "venv creato correttamente"
    else
        error "Impossibile creare venv:"
        cat /tmp/venv_err.log
        echo ""
        warn "Tentativo installazione python3-venv..."
        if command -v apt &>/dev/null && command -v sudo &>/dev/null; then
            sudo apt install -y python3-venv python3-full || {
                error "Installazione python3-venv fallita"
                exit 1
            }
            python3 -m venv venv || {
                error "Anche dopo installazione, venv non funziona"
                exit 1
            }
        else
            exit 1
        fi
    fi
fi

# Attiva venv
# shellcheck disable=SC1091
source venv/bin/activate
if [ "$VIRTUAL_ENV" = "" ]; then
    error "Attivazione venv fallita"
    exit 1
fi
success "venv attivato: $VIRTUAL_ENV"

# === 3. Aggiorna pip ===
info "[3/6] Aggiornamento pip..."
python -m pip install --upgrade pip 2>&1 | tail -3
success "pip aggiornato"

# === 4. Installa dipendenze ===
info "[4/6] Installazione dipendenze Python (potrebbe richiedere alcuni minuti)..."
if ! python -m pip install -r requirements.txt 2>&1 | tail -20; then
    error "Installazione dipendenze fallita!"
    echo ""
    echo "Se ricevi 'externally-managed-environment', prova:"
    echo "  sudo apt install python3-venv python3-full"
    echo "  e rilancia questo script"
    exit 1
fi
success "Dipendenze installate"

# === 5. Verifica ffmpeg ===
info "[5/6] Verifica ffmpeg..."
if ! command -v ffmpeg &>/dev/null; then
    warn "ffmpeg non trovato, tentativo installazione automatica..."
    if command -v apt &>/dev/null && command -v sudo &>/dev/null; then
        sudo apt install -y ffmpeg && success "ffmpeg installato" || {
            error "Installa ffmpeg manualmente: sudo apt install ffmpeg"
            exit 1
        }
    else
        error "Installa ffmpeg dal package manager del tuo sistema"
        exit 1
    fi
else
    success "ffmpeg presente"
fi

# === 6. Avvio server ===
echo ""
echo "==================================="
echo "  Server pronto!"
echo "  Apri: http://localhost:5000"
echo "  Premi CTRL+C per fermare"
echo "==================================="
echo ""

info "[6/6] Avvio server..."
python app.py