# Servizio di traduzione con deep-translator (Google Translate gratuito)
from deep_translator import GoogleTranslator


class TranslatorService:
    """Wrapper per Google Translate tramite deep-translator (gratuito, no API key)."""

    SUPPORTED_LANGUAGES = {
        "it": "Italiano",
        "en": "Inglese",
        "es": "Spagnolo",
        "fr": "Francese",
        "de": "Tedesco",
        "pt": "Portoghese",
        "ru": "Russo",
        "ja": "Giapponese",
        "zh": "Cinese (semplificato)",
        "zh-TW": "Cinese (tradizionale)",
        "ko": "Coreano",
        "ar": "Arabo",
        "hi": "Hindi",
        "nl": "Olandese",
        "pl": "Polacco",
        "tr": "Turco",
        "sv": "Svedese",
        "da": "Danese",
        "fi": "Finlandese",
        "no": "Norvegese",
        "cs": "Ceco",
        "el": "Greco",
        "he": "Ebraico",
        "id": "Indonesiano",
        "ro": "Rumeno",
        "uk": "Ucraino",
        "vi": "Vietnamita",
        "th": "Thai",
    }

    # Limite caratteri per singola richiesta di Google Translate
    MAX_CHARS = 4500

    def translate(self, text: str, target: str = "en", source: str = "auto") -> str:
        """Traduce un testo nella lingua target. Spezza il testo se troppo lungo."""
        if not text or not text.strip():
            return ""

        target = target.lower()
        if target not in self.SUPPORTED_LANGUAGES and target != "auto":
            # fallback comuni
            target = target.split("-")[0]

        # Spezza in chunks se troppo lungo
        if len(text) <= self.MAX_CHARS:
            return self._translate_chunk(text, target, source)

        # Spezza rispettando i periodi
        chunks = self._split_into_chunks(text, self.MAX_CHARS)
        translated_chunks = []
        for chunk in chunks:
            translated_chunks.append(self._translate_chunk(chunk, target, source))
        return " ".join(translated_chunks)

    @staticmethod
    def _translate_chunk(text: str, target: str, source: str) -> str:
        try:
            translator = GoogleTranslator(source=source, target=target)
            return translator.translate(text)
        except Exception as e:
            raise Exception(f"Traduzione fallita: {str(e)}")

    @staticmethod
    def _split_into_chunks(text: str, max_chars: int) -> list:
        """Spezza il testo in chunk rispettando i confini delle frasi."""
        chunks = []
        current = ""
        sentences = text.replace("\n", " ").split(". ")

        for sentence in sentences:
            candidate = (current + ". " + sentence).strip() if current else sentence
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                # Se una singola frase è più lunga del limite, spezza brutalmente
                if len(sentence) > max_chars:
                    for i in range(0, len(sentence), max_chars):
                        chunks.append(sentence[i:i + max_chars])
                    current = ""
                else:
                    current = sentence
        if current:
            chunks.append(current)
        return chunks