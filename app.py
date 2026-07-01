# Backend Flask
from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import os
import uuid
import threading
import time
import subprocess
from pathlib import Path
from datetime import datetime
from docx import Document
from docx.shared import Pt
from weasyprint import HTML
import markdown

from downloader import VideoDownloader
from transcriber import Transcriber
from translator_service import TranslatorService
from summarizer import Summarizer
from cookie_manager import refresh_cookies_from_chrome, write_cookies_directly

app = Flask(__name__)
CORS(app)

# Configurazione
BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"
AUDIO_DIR = BASE_DIR / "audio"
UPLOADS_DIR = BASE_DIR / "uploads"

for d in [DOWNLOADS_DIR, TRANSCRIPTS_DIR, AUDIO_DIR, UPLOADS_DIR]:
    d.mkdir(exist_ok=True)

# Stato globale dei job (in produzione usare Redis/DB)
jobs = {}

# Servizi globali (inizializzati lazy per velocizzare l'avvio)
_downloader = None
_transcriber = None
_translator = None
_summarizer = None


def get_downloader():
    global _downloader
    if _downloader is None:
        _downloader = VideoDownloader(DOWNLOADS_DIR, AUDIO_DIR)
    return _downloader


def get_transcriber():
    global _transcriber
    if _transcriber is None:
        _transcriber = Transcriber()
    return _transcriber


def get_translator():
    global _translator
    if _translator is None:
        _translator = TranslatorService()
    return _translator


def get_summarizer():
    global _summarizer
    if _summarizer is None:
        _summarizer = Summarizer()
    return _summarizer


def update_job(job_id, **kwargs):
    if job_id in jobs:
        jobs[job_id].update(kwargs)


def process_video(job_id, url, model_size="base", language=None, with_timestamps=True):
    """Pipeline completa: download -> estrazione audio -> trascrizione."""
    try:
        # 1. Download video info (non bloccante se fallisce)
        info = {"title": "Senza titolo", "duration": 0, "thumbnail": None}
        try:
            update_job(job_id, status="fetching_info", progress=5,
                       message="Recupero informazioni video...")
            downloader = get_downloader()
            info = downloader.get_info(url)
            update_job(job_id, title=info.get("title", "Senza titolo"),
                       duration=info.get("duration", 0),
                       thumbnail=info.get("thumbnail"))
        except Exception as info_err:
            # Se get_info fallisce (es. TikTok auth), prova direttamente il download
            print(f"[WARN] get_info fallito: {info_err}")
            update_job(job_id, status="downloading", progress=15,
                       message=f"Info non disponibili ({str(info_err)[:50]}). Procedo con il download...")

        # 2. Download audio
        update_job(job_id, status="downloading", progress=20,
                   message="Download audio in corso...")
        try:
            downloader = get_downloader()
            audio_path = downloader.download_audio(url, job_id)
        except Exception as dl_err:
            # Se fallisce il download, rilancia con messaggio dettagliato
            raise dl_err
        update_job(job_id, progress=50, message="Audio scaricato, avvio trascrizione...")

        # 3. Trascrizione
        update_job(job_id, status="transcribing", progress=45,
                   message="Trascrizione audio (può richiedere alcuni minuti)...")

        transcriber = get_transcriber()
        result = transcriber.transcribe(
            audio_path,
            model_size=model_size,
            language=language,
            with_timestamps=with_timestamps
        )

        update_job(job_id, progress=90, message="Trascrizione completata!")

        # 4. Salvataggio trascrizione
        transcript_id = job_id
        txt_path = TRANSCRIPTS_DIR / f"{transcript_id}.txt"
        srt_path = TRANSCRIPTS_DIR / f"{transcript_id}.srt"
        json_path = TRANSCRIPTS_DIR / f"{transcript_id}.json"

        # Salva TXT plain
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(result["full_text"])

        # Salva SRT (sottotitoli)
        srt_content = result.get("srt", "")
        if srt_content:
            with open(srt_path, "w", encoding="utf-8") as f:
                f.write(srt_content)

        # Salva JSON completo
        import json
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({
                "text": result["full_text"],
                "segments": result["segments"],
                "language": result["language"],
                "duration": result["duration"],
                "title": info.get("title"),
                "source_url": url,
                "created_at": datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)

        # Pulizia audio (opzionale)
        try:
            os.remove(audio_path)
        except Exception:
            pass

        update_job(job_id,
                   status="completed",
                   progress=100,
                   message="Completato!",
                   transcript_id=transcript_id,
                   text=result["full_text"],
                   segments=result["segments"],
                   language=result["language"],
                   duration=result["duration"])

    except Exception as e:
        update_job(job_id, status="error", progress=0,
                   message=f"Errore: {str(e)}")


def process_file(job_id, file_path, model_size="base", language=None, with_timestamps=True):
    """Processa un file locale: estrazione audio -> trascrizione."""
    try:
        info = {"title": Path(file_path).name, "duration": 0, "thumbnail": None}
        update_job(job_id, status="preparing", progress=10,
                   message="Preparazione file...")

        # Ottieni durata (opzionale)
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(file_path)],
                capture_output=True, text=True
            )
            if result.returncode == 0 and result.stdout.strip():
                info["duration"] = float(result.stdout.strip())
        except Exception:
            pass

        update_job(job_id, title=info["title"], duration=info.get("duration", 0))

        # Converti a MP3 se non lo è già
        audio_path = AUDIO_DIR / f"{job_id}.mp3"
        update_job(job_id, status="converting", progress=20,
                   message="Conversione audio...")
        
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(file_path), "-vn",
             "-acodec", "libmp3lame", "-ab", "128k", str(audio_path)],
            capture_output=True, text=True
        )

        # 3. Trascrizione
        update_job(job_id, status="transcribing", progress=45,
                   message="Trascrizione audio (può richiedere alcuni minuti)...")

        transcriber = get_transcriber()
        result = transcriber.transcribe(
            audio_path,
            model_size=model_size,
            language=language,
            with_timestamps=with_timestamps
        )

        update_job(job_id, progress=90, message="Trascrizione completata!")

        # 4. Salvataggio trascrizione
        transcript_id = job_id
        txt_path = TRANSCRIPTS_DIR / f"{transcript_id}.txt"
        srt_path = TRANSCRIPTS_DIR / f"{transcript_id}.srt"
        vtt_path = TRANSCRIPTS_DIR / f"{transcript_id}.vtt"
        json_path = TRANSCRIPTS_DIR / f"{transcript_id}.json"

        # Salva TXT plain
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(result["full_text"])

        # Salva SRT (sottotitoli)
        srt_content = result.get("srt", "")
        if srt_content:
            with open(srt_path, "w", encoding="utf-8") as f:
                f.write(srt_content)

        # Salva VTT
        vtt_content = "WEBVTT\n\n"
        for seg in result.get("segments", []):
            start = format_timestamp(seg["start"], "vtt")
            end = format_timestamp(seg["end"], "vtt")
            vtt_content += f"{start} --> {end}\n{seg['text'].strip()}\n\n"
        with open(vtt_path, "w", encoding="utf-8") as f:
            f.write(vtt_content)

        # Salva JSON completo
        import json
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({
                "text": result["full_text"],
                "segments": result["segments"],
                "language": result["language"],
                "duration": result["duration"],
                "title": info.get("title"),
                "source_file": Path(file_path).name,
                "created_at": datetime.now().isoformat()
            }, f, ensure_ascii=False, indent=2)

        # Pulizia
        try:
            os.remove(audio_path)
            os.remove(file_path)
        except Exception:
            pass

        update_job(job_id,
                   status="completed",
                   progress=100,
                   message="Completato!",
                   transcript_id=transcript_id,
                   text=result["full_text"],
                   segments=result["segments"],
                   language=result["language"],
                   duration=result["duration"])

    except Exception as e:
        update_job(job_id, status="error", progress=0,
                   message=f"Errore: {str(e)}")


def format_timestamp(seconds, fmt="srt"):
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    if fmt == "vtt":
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/transcribe", methods=["POST"])
def transcribe():
    """Avvia una trascrizione: accetta sia URL che file upload."""
    job_id = str(uuid.uuid4())
    model_size = request.form.get("model_size", "base")
    language = request.form.get("language") or None
    with_timestamps = request.form.get("with_timestamps", "true").lower() == "true"

    # Controlla se c'è un file
    if 'file' in request.files and request.files['file'].filename != '':
        file = request.files['file']
        file_ext = Path(file.filename).suffix
        file_path = UPLOADS_DIR / f"{job_id}{file_ext}"
        file.save(str(file_path))
        
        jobs[job_id] = {
            "id": job_id,
            "source_type": "file",
            "source_name": file.filename,
            "status": "queued",
            "progress": 0,
            "message": "In coda...",
            "created_at": datetime.now().isoformat()
        }

        thread = threading.Thread(
            target=process_file,
            args=(job_id, file_path, model_size, language, with_timestamps)
        )
        thread.start()

        return jsonify({"job_id": job_id})

    # Altrimenti usa URL
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    model_size = data.get("model_size", "base")
    language = data.get("language") or None
    with_timestamps = data.get("with_timestamps", True)

    if not url:
        return jsonify({"error": "URL o file mancante"}), 400

    # Validazione URL base
    if not url.startswith(("http://", "https://")):
        return jsonify({"error": "URL non valido"}), 400

    jobs[job_id] = {
        "id": job_id,
        "url": url,
        "source_type": "url",
        "status": "queued",
        "progress": 0,
        "message": "In coda...",
        "created_at": datetime.now().isoformat()
    }

    thread = threading.Thread(
        target=process_video,
        args=(job_id, url, model_size, language, with_timestamps)
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def status(job_id):
    """Ritorna lo stato di un job."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job non trovato"}), 404
    return jsonify(job)


@app.route("/api/translate", methods=["POST"])
def translate():
    """Traduce un testo già trascritto."""
    data = request.get_json() or {}
    text = data.get("text", "").strip()
    target = data.get("target", "en")  # lingua di destinazione

    if not text:
        return jsonify({"error": "Testo mancante"}), 400

    try:
        translator = get_translator()
        translated = translator.translate(text, target=target)
        return jsonify({"translated": translated, "target": target})
    except Exception as e:
        return jsonify({"error": f"Errore traduzione: {str(e)}"}), 500


@app.route("/api/summarize", methods=["POST"])
def summarize():
    """Genera un riassunto del testo trascritto."""
    data = request.get_json() or {}
    text = data.get("text", "").strip()
    max_sentences = int(data.get("max_sentences", 5))

    if not text:
        return jsonify({"error": "Testo mancante"}), 400

    try:
        summarizer = get_summarizer()
        summary = summarizer.summarize(text, max_sentences=max_sentences)
        keywords = summarizer.extract_keywords(text, top_k=10)
        stats = summarizer.stats(text)
        return jsonify({
            "summary": summary,
            "keywords": keywords,
            "stats": stats
        })
    except Exception as e:
        return jsonify({"error": f"Errore riassunto: {str(e)}"}), 500


@app.route("/api/download/<transcript_id>.<fmt>")
def download_file(transcript_id, fmt):
    """Scarica la trascrizione in vari formati."""
    fmt = fmt.lower()
    json_path = TRANSCRIPTS_DIR / f"{transcript_id}.json"
    if not json_path.exists():
        return jsonify({"error": "Trascrizione non trovata"}), 404

    # Carica JSON
    import json
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if fmt in ("txt", "srt", "json", "vtt"):
        path = TRANSCRIPTS_DIR / f"{transcript_id}.{fmt}"
        if path.exists():
            mimetype = {
                "txt": "text/plain",
                "srt": "text/plain",
                "vtt": "text/vtt",
                "json": "application/json"
            }.get(fmt, "text/plain")
            return send_file(path, as_attachment=True, mimetype=mimetype)

    if fmt == "docx":
        doc_path = TRANSCRIPTS_DIR / f"{transcript_id}.docx"
        if not doc_path.exists():
            doc = Document()
            doc.add_heading(data.get("title", "Trascrizione"), 0)
            doc.add_paragraph(data.get("text", ""))
            doc.save(doc_path)
        return send_file(doc_path, as_attachment=True, mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    if fmt == "pdf":
        pdf_path = TRANSCRIPTS_DIR / f"{transcript_id}.pdf"
        if not pdf_path.exists():
            md = f"# {data.get('title', 'Trascrizione')}\n\n{data.get('text', '')}"
            html = markdown.markdown(md)
            HTML(string=html).write_pdf(pdf_path)
        return send_file(pdf_path, as_attachment=True, mimetype="application/pdf")

    # TXT con timestamp
    if fmt == "txt-timestamps":
        content = ""
        for seg in data.get("segments", []):
            start = format_timestamp(seg["start"], "srt").replace(",", ".")
            end = format_timestamp(seg["end"], "srt").replace(",", ".")
            content += f"[{start} -> {end}] {seg['text'].strip()}\n"
        return content, 200, {"Content-Type": "text/plain"}

    return jsonify({"error": "Formato non supportato"}), 400


@app.route("/api/save-transcription/<transcript_id>", methods=["POST"])
def save_transcription(transcript_id):
    """Salva una trascrizione modificata."""
    json_path = TRANSCRIPTS_DIR / f"{transcript_id}.json"
    if not json_path.exists():
        return jsonify({"error": "Trascrizione non trovata"}), 404

    import json
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    data["text"] = request.json.get("text", data["text"])
    data["segments"] = request.json.get("segments", data["segments"])
    data["edited_at"] = datetime.now().isoformat()

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Aggiorna anche il TXT
    txt_path = TRANSCRIPTS_DIR / f"{transcript_id}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(data["text"])

    return jsonify({"success": True})


@app.route("/api/translate", methods=["POST"])
def translate_endpoint():
    """Traduci il testo nella lingua specificata."""
    data = request.get_json() or {}
    text = data.get("text", "")
    target_lang = data.get("target_lang", "en")

    if not text:
        return jsonify({"error": "Testo mancante"}), 400

    try:
        translator = get_translator()
        translated = translator.translate(text, target_lang=target_lang)
        return jsonify({"translated_text": translated})
    except Exception as e:
        return jsonify({"error": f"Errore traduzione: {str(e)}"}), 500


@app.route("/api/translate-languages")
def translate_languages():
    """Lingue supportate per la traduzione (Google Translate supporta molte)."""
    langs = [
        {"code": "en", "name": "Inglese"},
        {"code": "it", "name": "Italiano"},
        {"code": "es", "name": "Spagnolo"},
        {"code": "fr", "name": "Francese"},
        {"code": "de", "name": "Tedesco"},
        {"code": "pt", "name": "Portoghese"},
        {"code": "ru", "name": "Russo"},
        {"code": "ja", "name": "Giapponese"},
        {"code": "zh-CN", "name": "Cinese (Semplificato)"},
        {"code": "ko", "name": "Coreano"},
        {"code": "ar", "name": "Arabo"},
        {"code": "hi", "name": "Hindi"},
        {"code": "nl", "name": "Olandese"},
        {"code": "pl", "name": "Polacco"},
        {"code": "tr", "name": "Turco"},
    ]
    return jsonify(langs)


@app.route("/api/languages")
def languages():
    """Lista delle lingue supportate per la trascrizione."""
    return jsonify({
        "transcription": [
            {"code": "auto", "name": "Auto-detect"},
            {"code": "it", "name": "Italiano"},
            {"code": "en", "name": "Inglese"},
            {"code": "es", "name": "Spagnolo"},
            {"code": "fr", "name": "Francese"},
            {"code": "de", "name": "Tedesco"},
            {"code": "pt", "name": "Portoghese"},
            {"code": "ru", "name": "Russo"},
            {"code": "ja", "name": "Giapponese"},
            {"code": "zh", "name": "Cinese"},
            {"code": "ko", "name": "Coreano"},
            {"code": "ar", "name": "Arabo"},
            {"code": "hi", "name": "Hindi"},
            {"code": "nl", "name": "Olandese"},
            {"code": "pl", "name": "Polacco"},
            {"code": "tr", "name": "Turco"},
        ],
        "models": [
            {"id": "tiny", "name": "Tiny (veloce, qualità base)", "size": "~75 MB"},
            {"id": "base", "name": "Base (bilanciato, consigliato)", "size": "~150 MB"},
            {"id": "small", "name": "Small (buona qualità)", "size": "~500 MB"},
            {"id": "medium", "name": "Medium (ottima qualità)", "size": "~1.5 GB"},
            {"id": "large-v3", "name": "Large-v3 (massima qualità)", "size": "~3 GB"},
        ]
    })


@app.route("/api/cookies-status")
def cookies_status():
    """Verifica se ci sono cookies disponibili (file o browser)."""
    cookies_file = BASE_DIR / "cookies.txt"
    return jsonify({
        "cookies_file_exists": cookies_file.exists() and cookies_file.stat().st_size > 0,
        "cookies_file_path": str(cookies_file),
        "browsers_hint": [
            "chrome", "firefox", "brave", "chromium", "edge", "opera"
        ]
    })


@app.route("/api/upload-cookies", methods=["POST"])
def upload_cookies():
    """Upload di un file cookies.txt (formato Netscape, export da browser)."""
    if 'cookies_file' not in request.files:
        return jsonify({"error": "Nessun file caricato"}), 400

    file = request.files['cookies_file']
    if file.filename == '':
        return jsonify({"error": "Nome file vuoto"}), 400

    if not file.filename.endswith(('.txt', '.cookies')):
        return jsonify({"error": "Il file deve essere .txt (formato Netscape)"}), 400

    cookies_path = BASE_DIR / "cookies.txt"
    file.save(str(cookies_path))
    return jsonify({
        "success": True,
        "message": "Cookies salvati. Riavvia il server per applicarli (oppure funzioneranno al prossimo download).",
        "path": str(cookies_path)
    })


@app.route("/api/history")
def history():
    """Storico delle trascrizioni recenti."""
    history = []
    for json_file in sorted(TRANSCRIPTS_DIR.glob("*.json"),
                            key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
        try:
            import json
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            history.append({
                "id": json_file.stem,
                "title": data.get("title", "Senza titolo"),
                "language": data.get("language"),
                "duration": data.get("duration"),
                "source_url": data.get("source_url"),
                "created_at": data.get("created_at"),
                "preview": data.get("text", "")[:200]
            })
        except Exception:
            continue
    return jsonify(history)


@app.route("/api/test-yt-dlp", methods=["POST"])
def test_yt_dlp():
    """Testa yt-dlp con il comando esatto che funziona per l'utente (--cookies-from-browser chrome)!"""
    import subprocess
    data = request.get_json() or {}
    url = data.get("url") or "https://www.tiktok.com/@androoagi/video/7636984528522824991"

    # Usiamo sempre --cookies-from-browser chrome, perché sappiamo che funziona per l'utente!
    cmd = [
        "/usr/bin/yt-dlp",
        "--cookies-from-browser", "chrome",
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "128K",
        "--dump-json",
        "--no-playlist",
        "--no-part",
        "--output", "/tmp/test-%(id)s.%(ext)s",
        url
    ]
    print(f"[DEBUG][TEST] Eseguo: {' '.join(cmd[:-1])} [URL nascosto]")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )
        return jsonify({
            "success": result.returncode == 0,
            "return_code": result.returncode,
            "stdout": result.stdout[:1000] + ("..." if len(result.stdout) > 1000 else ""),
            "stderr": result.stderr[:1000] + ("..." if len(result.stderr) > 1000 else ""),
            "cmd": cmd
        })
    except subprocess.TimeoutExpired:
        return jsonify({"success": False, "error": "Timeout (120s)"}), 504


@app.route("/api/refresh-cookies", methods=["POST"])
def refresh_cookies():
    """
    Tenta di leggere i cookies da Chrome e aggiornare cookies.txt.
    Richiede che l'utente sia loggato su TikTok/YouTube nel browser.
    """
    cookies_path = BASE_DIR / "cookies.txt"
    domains = request.get_json().get("domains") if request.is_json else None
    if not domains:
        domains = ["tiktok.com", "youtube.com", "twitter.com", "x.com"]

    result = write_cookies_directly(cookies_path)
    if not result["success"]:
        result = refresh_cookies_from_chrome(cookies_path, domains=domains)

    if result.get("success"):
        return jsonify({
            "success": True,
            "count": result.get("count"),
            "source": result.get("source"),
            "message": f"Cookies aggiornati da {result.get('source', 'Chrome')}"
        })
    else:
        return jsonify({
            "success": False,
            "error": result.get("error", "Impossibile leggere cookies da Chrome")
        }), 500


@app.route("/api/diagnose")
def diagnose():
    """Diagnostica del downloader (chiamata opzionale con ?url=...)."""
    url = request.args.get("url")
    downloader = get_downloader()
    return jsonify(downloader.get_diagnostic(url))


@app.route("/api/load/<transcript_id>")
def load_transcript(transcript_id):
    """Carica una trascrizione dallo storico."""
    json_path = TRANSCRIPTS_DIR / f"{transcript_id}.json"
    if not json_path.exists():
        return jsonify({"error": "Trascrizione non trovata"}), 404
    import json
    with open(json_path, "r", encoding="utf-8") as f:
        return jsonify(json.load(f))


if __name__ == "__main__":
    print("=" * 60)
    print("Video Transcriber Server")
    print("Apri il browser su: http://localhost:5000")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)