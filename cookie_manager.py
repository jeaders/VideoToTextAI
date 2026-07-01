# Cookie manager - legge cookies da Chrome/browser e li salva in formato Netscape
import subprocess
import json
from pathlib import Path
from datetime import datetime, timezone


def chrome_epoch_to_netscape(chrome_timestamp: int) -> int:
    """Converte timestamp Chrome (microsecondi dal 1601-01-01) in Unix epoch."""
    # Chrome: microsecondi dal 1601-01-01
    # Unix: secondi dal 1970-01-01
    # Differenza: 11644473600 secondi
    if chrome_timestamp == 0:
        return 0  # session cookie
    unix_seconds = (chrome_timestamp / 1_000_000) - 11644473600
    return int(unix_seconds)


def save_cookies_netscape(cookies: list, output_path: Path) -> int:
    """
    Salva una lista di cookies in formato Netscape (standard per yt-dlp).
    Ritorna il numero di cookies salvati.
    """
    lines = [
        "# Netscape HTTP Cookie File",
        "# https://curl.haxx.se/rfc/cookie_spec.html",
        "# This is a generated file! Do not edit.",
        ""
    ]

    for c in cookies:
        domain = c.get('domain', '')
        # Rimuovi il punto iniziale se presente (Netscape vuole entrambi)
        http_only = "FALSE"
        path = c.get('path', '/')
        secure = "TRUE" if c.get('secure', False) else "FALSE"
        expires = chrome_epoch_to_netscape(c.get('expires', 0) or 0)
        name = c.get('name', '')
        value = c.get('value', '')

        # Per domain che inizia con . il flag include_subdomains è TRUE
        include_subdomains = "TRUE" if domain.startswith('.') else "FALSE"

        lines.append(f"{domain}\t{http_only}\t{path}\t{secure}\t{expires}\t{name}\t{value}")

    output_path.write_text("\n".join(lines), encoding='utf-8')
    return len(cookies)


def read_chrome_cookies_with_browser_cookie3(filter_domain: str = None) -> list:
    """Legge cookies da Chrome usando browser-cookie3."""
    try:
        import browser_cookie3
    except ImportError:
        return []

    try:
        cj = browser_cookie3.chrome()
        cookies = []
        for c in cj:
            if filter_domain and filter_domain not in c.domain:
                continue
            cookies.append({
                'domain': c.domain,
                'path': c.path,
                'secure': c.secure,
                'expires': int(c.expires) if c.expires else 0,
                'name': c.name,
                'value': c.value
            })
        return cookies
    except Exception as e:
        print(f"[ERRORE] browser-cookie3 Chrome: {e}")
        return []


def refresh_cookies_from_chrome(output_path: Path, domains: list = None) -> dict:
    """
    Tenta di leggere i cookies da Chrome e salvarli in formato Netscape.
    Ritorna dict con success, count, source, error.
    """
    result = {
        "success": False,
        "count": 0,
        "source": None,
        "error": None
    }

    # Metodo 1: browser-cookie3 (legge direttamente dal DB Chrome)
    try:
        all_cookies = read_chrome_cookies_with_browser_cookie3()
        if all_cookies:
            # Filtra per domini richiesti se specificati
            if domains:
                filtered = []
                for c in all_cookies:
                    for d in domains:
                        if d in c['domain']:
                            filtered.append(c)
                            break
                cookies = filtered
            else:
                cookies = all_cookies

            if cookies:
                count = save_cookies_netscape(cookies, output_path)
                result.update({
                    "success": True,
                    "count": count,
                    "source": "browser-cookie3 (Chrome)"
                })
                return result
    except Exception as e:
        result["error"] = f"browser-cookie3: {str(e)}"

    # Metodo 2: yt-dlp subprocess (fallback)
    # Anche se non restituisce cookies in un file, possiamo verificare se Chrome è accessibile
    try:
        # Test: prova a scaricare info di un video test (non salva nulla)
        # Se funziona senza errori di autenticazione, Chrome è OK
        test_result = subprocess.run(
            ['yt-dlp', '--cookies-from-browser', 'chrome',
             '--dump-json', '--no-warnings', '--skip-download',
             '--no-playlist',
             'https://www.tiktok.com'],
            capture_output=True, text=True, timeout=30
        )

        if 'login' in test_result.stderr.lower() or 'cookies' in test_result.stderr.lower():
            if not result["error"]:
                result["error"] = "yt-dlp: Chrome richiede autenticazione o keyring non accessibile"
        elif test_result.returncode == 0:
            # yt-dlp funziona con Chrome! ma non abbiamo i cookies in un file
            # L'utente può usare --cookies-from-browser direttamente
            result.update({
                "success": True,
                "count": -1,  # non sappiamo quanti
                "source": "yt-dlp --cookies-from-browser chrome (funziona ma cookies non esportati)"
            })
            return result
    except Exception as e:
        if not result["error"]:
            result["error"] = f"yt-dlp: {str(e)}"

    return result


def write_cookies_directly(output_path: Path) -> dict:
    """
    Approccio diretto: usa browser-cookie3 per leggere TUTTI i cookies di Chrome
    e li salva in un file Netscape.
    """
    try:
        import browser_cookie3
        cj = browser_cookie3.chrome()
        cookies = []
        for c in cj:
            cookies.append({
                'domain': c.domain,
                'path': c.path,
                'secure': c.secure,
                'expires': int(c.expires) if c.expires else 0,
                'name': c.name,
                'value': c.value
            })

        if not cookies:
            return {"success": False, "error": "Nessun cookie trovato in Chrome"}

        count = save_cookies_netscape(cookies, output_path)
        return {"success": True, "count": count}
    except Exception as e:
        return {"success": False, "error": str(e)}