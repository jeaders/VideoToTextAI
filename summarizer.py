# Riassunto testuale + estrazione keyword + statistiche (TextRank-like, senza dipendenze pesanti)
import re
from collections import Counter
from typing import List, Tuple


# Stopwords multilingua essenziali (per non dipendere da NLTK)
STOPWORDS = {
    "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "di", "del", "dello",
    "della", "dei", "degli", "delle", "da", "dal", "dallo", "dalla", "dai", "dagli",
    "dalle", "a", "al", "allo", "alla", "ai", "agli", "alle", "in", "nel", "nello",
    "nella", "nei", "negli", "nelle", "su", "sul", "sullo", "sulla", "sui", "sugli",
    "sulle", "per", "tra", "fra", "con", "senza", "sotto", "sopra", "e", "ed", "o",
    "ma", "che", "chi", "cui", "non", "si", "no", "è", "sono", "sì", "io", "tu",
    "lui", "lei", "noi", "voi", "loro", "questo", "quello", "mia", "mia", "tuo",
    "suo", "nostro", "vostro", "the", "a", "an", "and", "or", "but", "of", "to",
    "in", "on", "at", "by", "for", "with", "without", "is", "are", "was", "were",
    "be", "been", "being", "have", "has", "had", "do", "does", "did", "this", "that",
    "these", "those", "i", "you", "he", "she", "it", "we", "they", "what", "which",
    "who", "when", "where", "why", "how", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "can", "will", "just", "don", "should",
    "now", "as", "if", "then", "than", "because", "while", "le", "de", "du", "der",
    "das", "die", "ein", "eine", "und", "oder", "aber", "ist", "sind", "war",
    "waren", "hat", "haben", "wird", "werden", "se", "si", "es", "un", "una",
    "y", "o", "pero", "por", "para", "con", "sin", "sobre", "entre"
}


class Summarizer:
    """Riassunto estrattivo basato su TextRank semplificato + frequenza."""

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        text = re.sub(r'\s+', ' ', text).strip()
        # Spezza su . ! ? seguiti da spazio e maiuscola
        sentences = re.split(r'(?<=[.!?])\s+(?=[A-ZÀ-Ý])', text)
        return [s.strip() for s in sentences if len(s.strip()) > 10]

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return re.findall(r'\b[a-zA-Zà-ÿÀ-Ÿ]{3,}\b', text.lower())

    def _sentence_scores(self, sentences: List[str]) -> List[Tuple[int, float]]:
        """Calcola score per frase basato su frequenza parole (escludendo stopwords)."""
        # Calcola frequenza globale
        word_freq = Counter()
        for s in sentences:
            for w in self._tokenize(s):
                if w not in STOPWORDS:
                    word_freq[w] += 1

        if not word_freq:
            return [(i, 1.0) for i in range(len(sentences))]

        max_freq = max(word_freq.values())
        # Normalizza
        for w in word_freq:
            word_freq[w] /= max_freq

        # Score frasi
        scores = []
        for i, s in enumerate(sentences):
            words = self._tokenize(s)
            if not words:
                scores.append((i, 0.0))
                continue
            score = sum(word_freq.get(w, 0) for w in words) / len(words)
            # Bonus per posizione (prima e ultima frase sono importanti)
            if i == 0 or i == len(sentences) - 1:
                score *= 1.2
            scores.append((i, score))
        return scores

    def summarize(self, text: str, max_sentences: int = 5) -> str:
        """Genera un riassunto con il numero di frasi richiesto."""
        if not text or len(text.strip()) < 50:
            return text

        sentences = self._split_sentences(text)
        if len(sentences) <= max_sentences:
            return text

        scores = self._sentence_scores(sentences)
        # Prendi le top N frasi
        top = sorted(scores, key=lambda x: x[1], reverse=True)[:max_sentences]
        # Riordina per posizione originale
        top_indices = sorted([i for i, _ in top])
        summary = " ".join(sentences[i] for i in top_indices)
        return summary

    def extract_keywords(self, text: str, top_k: int = 10) -> List[dict]:
        """Estrae le parole chiave più rilevanti."""
        tokens = self._tokenize(text)
        filtered = [w for w in tokens if w not in STOPWORDS and len(w) > 3]
        counter = Counter(filtered)
        return [{"word": w, "count": c} for w, c in counter.most_common(top_k)]

    @staticmethod
    def stats(text: str) -> dict:
        """Statistiche di base sul testo."""
        words = re.findall(r'\b\w+\b', text)
        sentences = re.split(r'[.!?]+', text)
        sentences = [s for s in sentences if s.strip()]
        chars = len(text)
        # Tempo di lettura stimato: ~200 parole/minuto
        reading_time_min = len(words) / 200
        return {
            "characters": chars,
            "words": len(words),
            "sentences": len(sentences),
            "reading_time_min": round(reading_time_min, 1)
        }