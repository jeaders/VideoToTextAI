# Downloader video/audio - Usa subprocess yt-dlp (più affidabile dell'API Python)
import subprocess
import json
import re
from pathlib import Path
import os
import sys


class VideoDownloader:
    def __init__(self, downloads_dir: Path, audio_dir: Path):
        self.downloads_dir = Path(downloads_dir)
        self.audio_dir = Path(audio_dir)
        self.downloads_dir.mkdir(exist_ok=True)
        self.audio_dir.mkdir(exist_ok=True)
        self._yt_dlp_path = self._find_yt_dlp()

    def _find_yt_dlp(self) -> str:
        """Trova l'eseguibile yt-dlp: forza /usr/bin/yt-dlp se esiste, perché sappiamo che funziona per l'utente!"""
        # PRIORITA' 1: /usr/bin/yt-dlp (sappiamo che funziona per l'utente!)
        system_path = Path("/usr/bin/yt-dlp")
        if system_path.exists() and system_path.is_file():
            print(f"[INFO] Forza uso di {system_path} (funzionante per l'utente)")
            return str(system_path)

        # Poi venv
        venv_path = Path(sys.prefix) / "bin" / "yt-dlp"
        if venv_path.exists():
            print(f"[INFO] Uso yt-dlp del venv: {venv_path}")
            return str(venv_path)

        # Poi PATH di sistema
        import shutil
        found = shutil.which("yt-dlp")
        if found:
            print(f"[INFO] Uso yt-dlp da PATH: {found}")
            return found

        # Default
        return "yt-dlp"

    @staticmethod
    def is_valid_url(url: str) -> bool:
        """Validazione base URL."""
        pattern = re.compile(
            r'^https?://'
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'
            r'localhost|'
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
            r'(?::\d+)?'
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        return bool(pattern.match(url))

    def _get_cookies_args(self) -> list:
        """Costruisce argomenti CLI per cookies:
           - PRIORITA' 1: se browser-chrome funziona, usalo! (quello che ha funzionato per l'utente!)
           - PRIORITA' 2: se c'è cookies.txt, usalo
           - Se nessuna, nessun cookie (solo per siti pubblici)
        """
        # 1. Prova prima browser-cookie3 se disponibile, ma per TikTok meglio yt-dlp built-in!
        # 2. Prova yt-dlp --cookies-from-browser chrome (sappiamo che funziona per l'utente!)
        # Per sicurezza, verifichiamo velocemente se chrome è installato
        chrome_paths = [
            Path.home() / ".config" / "google-chrome",
            Path.home() / ".config" / "chromium"
        ]
        chrome_available = any(p.exists() for p in chrome_paths)

        if chrome_available:
            print(f"[INFO] Usiamo cookies da Chrome (--cookies-from-browser chrome)")
            return ["--cookies-from-browser", "chrome"]

        # 3. Altrimenti usa cookies.txt se esiste
        cookies_file = Path(__file__).parent / "cookies.txt"
        if cookies_file.exists() and cookies_file.stat().st_size > 0:
            print(f"[INFO] Usiamo cookies da file: {cookies_file}")
            return ["--cookies", str(cookies_file)]

        return []

    def get_info(self, url: str) -> dict:
        """Recupera metadati via subprocess yt-dlp."""
        cookies_args = self._get_cookies_args()

        cmd = [
            self._yt_dlp_path,
            *cookies_args,
            '--dump-json',
            '--no-playlist',
            '--no-warnings',
            '--skip-download',
            '--no-check-certificates',
            url
        ]

        print(f"[CMD] {' '.join(cmd[:6])}... [URL nascosta]")
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=60
            )
        except subprocess.TimeoutExpired:
            raise Exception("Timeout nel recupero info video")

        if result.returncode != 0:
            err = result.stderr.lower()
            if 'login' in err or 'cookies' in err or 'sign in' in err:
                raise Exception(
                    "Questa piattaforma richiede autenticazione. "
                    "Carica un file cookies.txt valido (formato Netscape) o controlla "
                    "di aver fatto login sul browser."
                )
            if 'private' in err or 'unavailable' in err:
                raise Exception(f"Video privato o non disponibile: {result.stderr[:300]}")
            if 'geo' in err or 'region' in err:
                raise Exception(f"Video bloccato per regione geografica: {result.stderr[:300]}")
            raise Exception(f"Errore yt-dlp: {result.stderr[:500]}")

        # Parse JSON output
        try:
            info = json.loads(result.stdout)
        except json.JSONDecodeError as e:
            raise Exception(f"Output yt-dlp non valido: {str(e)}\nOutput: {result.stdout[:200]}")

        return {
            'title': info.get('title', 'Senza titolo'),
            'duration': info.get('duration', 0) or 0,
            'thumbnail': info.get('thumbnail'),
            'uploader': info.get('uploader'),
            'view_count': info.get('view_count'),
            'description': (info.get('description') or '')[:500]
        }

    def download_audio(self, url: str, job_id: str) -> Path:
        """
        Scarica solo l'audio via subprocess yt-dlp.
        Usa CLI che è più affidabile dell'API Python per TikTok/cookies.
        """
        cookies_args = self._get_cookies_args()
        output_template = str(self.audio_dir / f"{job_id}.%(ext)s")

        # Strategia formati: prova diversi formati in ordine
        # Più aggressivo per TikTok/YouTube
        format_selector = (
            'bestaudio[ext=m4a]/'
            'bestaudio[ext=webm]/'
            'bestaudio/'
            'best'
        )

        cmd = [
            self._yt_dlp_path,
            *cookies_args,
            '-f', format_selector,
            '-x',  # extract audio
            '--audio-format', 'mp3',
            '--audio-quality', '128K',
            '-o', output_template,
            '--no-playlist',
            '--no-warnings',
            '--no-check-certificates',
            '--no-part',  # non lasciare file .part
            '--retries', '3',
            '--fragment-retries', '3',
            '--socket-timeout', '30',
            # Opzioni anti-blocco YouTube
            '--extractor-args', 'youtube:player_client=android,web,ios',
            url
        ]

        print(f"[CMD] Download audio per job {job_id}")
        print(f"[CMD] {' '.join(cmd[:8])}... [URL nascosta]")

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=600
            )
        except subprocess.TimeoutExpired:
            raise Exception("Timeout nel download (10 min)")

        if result.returncode != 0:
            err = result.stderr.lower()
            err_full = result.stderr

            if 'login' in err or 'cookies' in err or 'sign in' in err or 'authentication' in err:
                raise Exception(
                    "Autenticazione richiesta. Assicurati di:\n"
                    "1) Aver fatto login su TikTok/YouTube nel browser\n"
                    "2) Aver caricato un cookies.txt valido nell'interfaccia\n"
                    "3) I cookies non siano scaduti"
                )
            if 'requested format is not available' in err:
                # Fallback: prova con formato più generico
                return self._download_audio_fallback(url, job_id, cookies_args)
            if 'private' in err or 'unavailable' in err:
                raise Exception(f"Video privato o non disponibile")
            if 'geo' in err or 'region' in err:
                raise Exception(f"Video bloccato per regione geografica")
            raise Exception(f"Errore download: {err_full[:500]}")

        # Cerca il file generato
        return self._find_generated_audio(job_id)

    def _download_audio_fallback(self, url: str, job_id: str, cookies_args: list) -> Path:
        """Fallback con formato generico per YouTube."""
        output_template = str(self.audio_dir / f"{job_id}.%(ext)s")

        cmd = [
            self._yt_dlp_path,
            *cookies_args,
            '-f', 'best/worst',
            '-x',
            '--audio-format', 'mp3',
            '--audio-quality', '96K',
            '-o', output_template,
            '--no-playlist',
            '--no-warnings',
            '--no-check-certificates',
            '--retries', '2',
            url
        ]
        print(f"[CMD] Fallback download per job {job_id}")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            raise Exception("Timeout nel download fallback")

        if result.returncode != 0:
            raise Exception(
                f"Formato audio non disponibile. Prova ad aggiornare yt-dlp:\n"
                f"  {self._yt_dlp_path} -U\n"
                f"Errore: {result.stderr[:300]}"
            )
        return self._find_generated_audio(job_id)

    def _find_generated_audio(self, job_id: str) -> Path:
        """Cerca e converte il file audio generato."""
        candidates = list(self.audio_dir.glob(f"{job_id}.*"))
        if not candidates:
            raise Exception("File audio non generato")

        # Preferisci .mp3
        mp3_candidates = [c for c in candidates if c.suffix == '.mp3']
        audio_path = mp3_candidates[0] if mp3_candidates else candidates[0]

        # Se non è mp3, converti
        if audio_path.suffix != '.mp3':
            mp3_path = self.audio_dir / f"{job_id}.mp3"
            print(f"[INFO] Conversione {audio_path.suffix} -> mp3")
            try:
                result = subprocess.run([
                    'ffmpeg', '-y', '-i', str(audio_path),
                    '-vn', '-acodec', 'libmp3lame', '-ab', '128k',
                    str(mp3_path)
                ], capture_output=True, text=True)
                if result.returncode == 0:
                    os.remove(audio_path)
                    return mp3_path
                else:
                    print(f"[WARN] Conversione ffmpeg fallita, uso originale")
                    return audio_path
            except Exception as e:
                print(f"[WARN] Errore conversione: {e}")
                return audio_path

        return audio_path

    def get_diagnostic(self, url: str = None) -> dict:
        """Diagnostica completa del downloader."""
        cookies_file = Path(__file__).parent / "cookies.txt"
        cookies_args = self._get_cookies_args()

        diag = {
            "yt_dlp_path": self._yt_dlp_path,
            "yt_dlp_exists": Path(self._yt_dlp_path).exists(),
            "cookies_file_exists": cookies_file.exists(),
            "cookies_file_size": cookies_file.stat().st_size if cookies_file.exists() else 0,
            "cookies_args_used": cookies_args,
            "ffmpeg_available": False,
            "test_url_provided": url is not None,
        }

        # Verifica ffmpeg
        try:
            r = subprocess.run(['ffmpeg', '-version'], capture_output=True, text=True, timeout=5)
            diag["ffmpeg_available"] = r.returncode == 0
        except Exception:
            pass

        # Verifica yt-dlp version
        try:
            r = subprocess.run([self._yt_dlp_path, '--version'],
                               capture_output=True, text=True, timeout=10)
            diag["yt_dlp_version"] = r.stdout.strip() if r.returncode == 0 else "unknown"
        except Exception as e:
            diag["yt_dlp_version"] = f"error: {e}"

        # Se URL fornito, prova get_info
        if url:
            try:
                info = self.get_info(url)
                diag["test_result"] = "OK"
                diag["test_title"] = info.get("title")
            except Exception as e:
                diag["test_result"] = f"FAILED: {str(e)}"

        return diag