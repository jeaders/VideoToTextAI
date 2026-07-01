# Video Transcriber

Sito web per trascrivere l'audio di qualsiasi video (YouTube, TikTok, Twitter/X, Instagram, Facebook, Vimeo, 1000+ piattaforme) in testo. 100% gratuito, nessuna API key richiesta.

## Stack tecnologico (tutto open source / gratuito)

- **Backend**: Python + Flask
- **Download video**: `yt-dlp` (supporta 1000+ siti)
- **Trascrizione**: `faster-whisper` (versione ottimizzata di OpenAI Whisper, locale e gratuita)
- **Traduzione**: `deep-translator` (Google Translate gratuito, no key)
- **Audio**: FFmpeg
- **Frontend**: HTML/CSS/JS vanilla

## Requisiti

- **Python 3.9+**
- **FFmpeg** (per estrazione audio)

### Installazione FFmpeg

```bash
# Ubuntu/Debian
sudo apt install ffmpeg

# Fedora
sudo dnf install ffmpeg

# macOS
brew install ffmpeg

# Windows (chocolatey)
choco install ffmpeg
```

## Installazione

```bash
# Clona o scarica il progetto, poi:
cd transcriptionvideo

# Crea ambiente virtuale
python3 -m venv venv
source venv/bin/activate    # Linux/macOS
# oppure: venv\Scripts\activate  # Windows

# Installa dipendenze
pip install -r requirements.txt

# Avvia il server
python app.py
```

Oppure usa lo script di avvio rapido:

```bash
chmod +x start.sh
./start.sh
```

Apri il browser su **http://localhost:5000**

## Funzionalità

### Principali
- Trascrizione di qualsiasi video via URL (YouTube, TikTok, Twitter/X, Instagram, Facebook, Vimeo, 1000+ piattaforme)
- Auto-detect della lingua parlata
- Selezione manuale della lingua
- Scelta del modello Whisper (tiny/base/small/medium/large-v3)

### Extra
- **Timestamp**: visualizzazione segmenti con orario (formato HH:MM:SS)
- **Ricerca nel testo**: trova parole chiave nella trascrizione
- **Riassunto automatico**: estrae le frasi più rilevanti (TextRank semplificato)
- **Keywords**: estrae le parole chiave più frequenti
- **Statistiche**: conteggio parole, frasi, tempo di lettura stimato
- **Traduzione automatica**: traduce in 28+ lingue tramite Google Translate
- **Download multi-formato**:
  - `.txt` - testo semplice
  - `.srt` - sottotitoli video
  - `.json` - dati strutturati (segmenti + metadati)
- **Storico**: tutte le trascrizioni recenti sono salvate e recuperabili
- **Copia rapida**: copia il testo intero o la traduzione negli appunti

## Modelli Whisper

| Modello | Dimensione | Velocità | Qualità | Uso consigliato |
|---------|-----------|----------|---------|------------------|
| tiny    | ~75 MB    | Molto veloce | Base | Test rapidi, audio chiaro |
| base    | ~150 MB   | Veloce | Buona | **Default consigliato** |
| small   | ~500 MB   | Media | Ottima | Audio di qualità media |
| medium  | ~1.5 GB   | Lenta | Eccellente | Podcast, interviste |
| large-v3 | ~3 GB    | Molto lenta | Massima | Trascrizioni professionali |

> I modelli vengono scaricati automaticamente la prima volta (poi cachati).

## Note

- **Tempo di elaborazione**: ~30s-3min per video di 5 minuti (dipende dal modello scelto e dalla CPU)
- **GPU**: di default usa CPU. Per abilitare CUDA (NVIDIA), modifica `transcriber.py` settando `device="cuda"`
- **Privacy**: tutto il processing avviene in locale. I dati non lasciano il tuo computer (eccetto la traduzione che usa Google Translate)
- **Storage**: audio e trascrizioni sono salvati in `audio/` e `transcripts/`. Cancellali periodicamente per liberare spazio

## Struttura progetto

```
transcriptionvideo/
├── app.py                 # Backend Flask (API)
├── downloader.py          # Download video/audio (yt-dlp)
├── transcriber.py         # Motore trascrizione (faster-whisper)
├── translator_service.py  # Traduzione (deep-translator)
├── summarizer.py          # Riassunto + keywords + stats
├── requirements.txt       # Dipendenze Python
├── start.sh               # Script avvio rapido
├── templates/
│   └── index.html         # Template HTML
└── static/
    ├── css/style.css      # Stili
    └── js/app.js          # Logica frontend
```

## API Endpoints

- `POST /api/transcribe` - Avvia una trascrizione
- `GET /api/status/<job_id>` - Stato di un job
- `POST /api/translate` - Traduce un testo
- `POST /api/summarize` - Genera riassunto + keywords
- `GET /api/download/<id>.<fmt>` - Download trascrizione (txt/srt/json)
- `GET /api/history` - Storico trascrizioni
- `GET /api/load/<id>` - Carica trascrizione dallo storico
- `GET /api/languages` - Lista lingue e modelli supportati

## Licenza

MIT - Software libero, usa/modifica/distribuisci come preferisci.# VideoToTextAI
