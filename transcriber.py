# Trascrizione audio con faster-whisper (Whisper ottimizzato)
from faster_whisper import WhisperModel
from pathlib import Path
import threading


class Transcriber:
    _model_cache = {}
    _cache_lock = threading.Lock()

    def __init__(self):
        self.device = "cpu"  # "cuda" se hai GPU NVIDIA
        self.compute_type = "int8"  # int8 per CPU, float16 per GPU

    def _get_model(self, model_size: str):
        """Lazy load + cache dei modelli."""
        with self._cache_lock:
            if model_size not in self._model_cache:
                print(f"Caricamento modello Whisper '{model_size}' (prima volta)...")
                self._model_cache[model_size] = WhisperModel(
                    model_size,
                    device=self.device,
                    compute_type=self.compute_type
                )
                print(f"Modello '{model_size}' caricato.")
            return self._model_cache[model_size]

    @staticmethod
    def _format_timestamp(seconds: float, srt_format: bool = False) -> str:
        """Formatta secondi in HH:MM:SS o SRT (HH:MM:SS,mmm)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds - int(seconds)) * 1000)

        if srt_format:
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    @staticmethod
    def _segments_to_srt(segments: list) -> str:
        """Converte segmenti in formato SRT."""
        srt_lines = []
        for i, seg in enumerate(segments, 1):
            start = Transcriber._format_timestamp(seg['start'], srt_format=True)
            end = Transcriber._format_timestamp(seg['end'], srt_format=True)
            text = seg['text'].strip()
            srt_lines.append(f"{i}\n{start} --> {end}\n{text}\n")
        return "\n".join(srt_lines)

    def transcribe(
        self,
        audio_path: Path,
        model_size: str = "base",
        language: str = None,
        with_timestamps: bool = True
    ) -> dict:
        """
        Trascrive un file audio.
        - model_size: tiny | base | small | medium | large-v3
        - language: codice lingua (es. 'it', 'en') o None per auto-detect
        """
        audio_path = Path(audio_path)
        if not audio_path.exists():
            raise FileNotFoundError(f"File audio non trovato: {audio_path}")

        model = self._get_model(model_size)

        # Parametri trascrizione
        transcribe_params = {
            "beam_size": 5,
            "best_of": 5,
            "temperature": 0.0,
            "vad_filter": True,  # Voice Activity Detection per ridurre rumore
            "vad_parameters": {
                "min_silence_duration_ms": 500
            }
        }

        if language and language != "auto":
            transcribe_params["language"] = language

        segments_iter, info = model.transcribe(
            str(audio_path),
            **transcribe_params
        )

        segments = []
        full_text_parts = []
        for seg in segments_iter:
            segments.append({
                "start": seg.start,
                "end": seg.end,
                "text": seg.text.strip(),
                "avg_logprob": getattr(seg, "avg_logprob", None),
            })
            full_text_parts.append(seg.text.strip())

        full_text = " ".join(full_text_parts).strip()
        srt_content = self._segments_to_srt(segments) if with_timestamps else ""

        return {
            "full_text": full_text,
            "segments": segments,
            "srt": srt_content,
            "language": info.language,
            "language_probability": info.language_probability,
            "duration": info.duration
        }