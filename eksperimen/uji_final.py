import csv
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from vosk import KaldiRecognizer, Model

from config.kata import Listener_Whisper_Config, comander_whisper
from config.setting import ALAMAT_MODEL_VOSK, ROOT_PROJECT, comanderconfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

TARGET_COMMANDS = ("next", "back", "log out")
TRIALS_PER_COMMAND = 10


@dataclass
class BenchmarkConfig:
    output_csv: Path = ROOT_PROJECT / "hasil_eksperimen" / "benchmark_stt.csv"
    sample_rate: int = 16000
    duration_sec: float = 3.0
    warmup_runs: int = 2
    pause_between_takes_sec: float = 0.8
    target_peak: float = 0.65


class LiveMicRecorder:
    """Merekam audio dari WO Mic ke RAM dan melakukan normalisasi gain ringan."""

    def __init__(
        self,
        sample_rate: int = 16000,
        duration_sec: float = 2.0,
        target_peak: float = 0.65,
    ) -> None:
        self.sample_rate = sample_rate
        self.duration_sec = duration_sec
        self.num_frames = int(sample_rate * duration_sec)
        self.target_peak = target_peak

    def _normalize_audio(
        self, raw_int16: np.ndarray
    ) -> tuple[bytes, np.ndarray, float]:
        audio_float = raw_int16.astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(np.square(audio_float))))
        peak = float(np.max(np.abs(audio_float)))

        # Jika suara masuk (bukan hening total) tapi pelan, angkat gain secara aman
        if peak > 0.005 and peak < self.target_peak:
            gain = min(self.target_peak / peak, 15.0)
            audio_float = np.clip(audio_float * gain, -1.0, 1.0)

        norm_int16 = (audio_float * 32767.0).astype(np.int16)
        return norm_int16.tobytes(), audio_float, rms

    def record_all_trials(
        self, pause_sec: float = 0.8
    ) -> list[tuple[str, str, int, bytes, np.ndarray]]:
        recorded_samples: list[tuple[str, str, int, bytes, np.ndarray]] = []
        total_takes = len(TARGET_COMMANDS) * TRIALS_PER_COMMAND
        current_take = 0

        logger.info(
            "=== FASE 1: REKAM SUARA VIA WO MIC (%d total percobaan) ===", total_takes
        )

        for cmd in TARGET_COMMANDS:
            # Ambil kata bahasa Indonesia utama dari kamus comander_whisper sebagai panduan ucap
            indo_phrases = comander_whisper.kata.get(cmd, [cmd])
            spoken_prompt = indo_phrases[0] if indo_phrases else cmd

            input(
                f"\n>>> Siap rekam 10x perintah '{cmd.upper()}' "
                f"(ucapkan: '{spoken_prompt}')? Tekan ENTER..."
            )
            for trial in range(1, TRIALS_PER_COMMAND + 1):
                current_take += 1
                logger.info(
                    "[%d/%d] Ucapkan '%s' (percobaan %d/%d) SEKARANG! (%.1f detik)",
                    current_take,
                    total_takes,
                    spoken_prompt,
                    trial,
                    TRIALS_PER_COMMAND,
                    self.duration_sec,
                )

                audio_int16 = sd.rec(
                    self.num_frames,
                    samplerate=self.sample_rate,
                    channels=1,
                    dtype="int16",
                )
                sd.wait()

                flat_int16 = audio_int16.reshape(-1)
                raw_bytes, audio_float32, rms = self._normalize_audio(flat_int16)
                logger.info("   -> Terekam | RMS awal: %.5f", rms)

                recorded_samples.append(
                    (cmd, spoken_prompt, trial, raw_bytes, audio_float32)
                )
                time.sleep(pause_sec)

        logger.info("Semua %d rekaman selesai disimpan di RAM!", len(recorded_samples))
        return recorded_samples


class CommandMatcher:
    """Mencocokkan teks transkripsi pada kamus masing-masing backend."""

    def __init__(self, command_dict: dict[str, list[str]]) -> None:
        self.filtered_dict = {cmd: command_dict.get(cmd, []) for cmd in TARGET_COMMANDS}

    def match(self, transcript: str) -> str:
        clean_text = transcript.strip().lower()
        if not clean_text:
            return "UNKNOWN"

        for command, phrases in self.filtered_dict.items():
            for phrase in phrases:
                if phrase.strip().lower() in clean_text:
                    return command
        return "UNKNOWN"


class VoskBenchmarkRunner:
    """Looping eksperimen khusus untuk model Vosk + kamus phonetic mapping."""

    def __init__(self, sample_rate: int = 16000, warmup_runs: int = 2) -> None:
        self.sample_rate = sample_rate
        self.warmup_runs = warmup_runs
        self.matcher = CommandMatcher(comanderconfig.kata)
        self.model: Model | None = None
        self.load_time_ms: float = 0.0

    def load_model(self) -> None:
        logger.info("Memuat model Vosk dari %s ...", ALAMAT_MODEL_VOSK)
        t0 = time.perf_counter()
        self.model = Model(str(ALAMAT_MODEL_VOSK))
        self.load_time_ms = (time.perf_counter() - t0) * 1000.0
        logger.info("Model Vosk siap dalam %.2f ms", self.load_time_ms)

    def _transcribe_bytes(self, raw_bytes: bytes) -> str:
        if self.model is None:
            raise RuntimeError("Model Vosk belum dimuat.")
        rec = KaldiRecognizer(self.model, self.sample_rate)
        rec.AcceptWaveform(raw_bytes)
        result = json.loads(rec.FinalResult())
        return result.get("text", "").strip()

    def run(
        self,
        samples: list[tuple[str, str, int, bytes, np.ndarray]],
        duration_sec: float,
    ) -> list[dict[str, Any]]:
        self.load_model()

        _, _, _, first_bytes, _ = samples[0]
        for _ in range(self.warmup_runs):
            self._transcribe_bytes(first_bytes)

        results: list[dict[str, Any]] = []
        logger.info("=== FASE 2A: LOOPING BENCHMARK VOSK (%d sampel) ===", len(samples))

        for idx, (expected_cmd, spoken_word, trial, raw_bytes, _) in enumerate(
            samples, start=1
        ):
            t0 = time.perf_counter()
            transcript = self._transcribe_bytes(raw_bytes)
            latency_ms = (time.perf_counter() - t0) * 1000.0

            predicted_cmd = self.matcher.match(transcript)
            is_correct = int(predicted_cmd == expected_cmd)
            rtf = (latency_ms / 1000.0) / duration_sec if duration_sec > 0 else 0.0

            logger.info(
                "[Vosk %d/%d] Ucap '%s' (%s #%d) | %.2f ms | Teks: '%s' -> %s",
                idx,
                len(samples),
                spoken_word,
                expected_cmd,
                trial,
                latency_ms,
                transcript,
                predicted_cmd,
            )

            results.append(
                {
                    "model": "vosk-small-en-us",
                    "percobaan_ke": trial,
                    "perintah_target": expected_cmd,
                    "kata_diucapkan": spoken_word,
                    "durasi_audio_detik": round(duration_sec, 2),
                    "transkripsi_mentah": transcript,
                    "prediksi_perintah": predicted_cmd,
                    "akurasi_benar": is_correct,
                    "model_load_ms": round(self.load_time_ms, 2),
                    "inference_latency_ms": round(latency_ms, 2),
                    "real_time_factor": round(rtf, 4),
                }
            )

        return results


class WhisperBenchmarkRunner:
    """Looping eksperimen khusus untuk model faster-whisper + kamus Indonesia."""

    def __init__(self, warmup_runs: int = 2) -> None:
        self.warmup_runs = warmup_runs
        self.matcher = CommandMatcher(comander_whisper.kata)
        self.model: WhisperModel | None = None
        self.load_time_ms: float = 0.0

    def load_model(self) -> None:
        cfg = Listener_Whisper_Config.config_model
        logger.info("Memuat model faster-whisper (%s) ...", cfg)
        t0 = time.perf_counter()
        self.model = WhisperModel(
            cfg["model_size_or_path"],
            device=cfg["device"],
            compute_type=cfg["compute_type"],
        )
        self.load_time_ms = (time.perf_counter() - t0) * 1000.0
        logger.info("Model faster-whisper siap dalam %.2f ms", self.load_time_ms)

    def _transcribe_float(self, audio_float32: np.ndarray) -> str:
        if self.model is None:
            raise RuntimeError("Model faster-whisper belum dimuat.")
        t_cfg = Listener_Whisper_Config.transcribe
        segments, _ = self.model.transcribe(
            audio_float32,
            language=t_cfg["language"],
            beam_size=t_cfg["beam_size"],
            vad_filter=t_cfg["vad_filter"],
            condition_on_previous_text=t_cfg["condition_on_previous_text"],
        )
        return " ".join(seg.text.strip() for seg in segments).strip()

    def run(
        self,
        samples: list[tuple[str, str, int, bytes, np.ndarray]],
        duration_sec: float,
    ) -> list[dict[str, Any]]:
        self.load_model()

        _, _, _, _, first_float = samples[0]
        for _ in range(self.warmup_runs):
            self._transcribe_float(first_float)

        results: list[dict[str, Any]] = []
        logger.info(
            "=== FASE 2B: LOOPING BENCHMARK FASTER-WHISPER (%d sampel) ===",
            len(samples),
        )

        for idx, (expected_cmd, spoken_word, trial, _, audio_float32) in enumerate(
            samples, start=1
        ):
            t0 = time.perf_counter()
            transcript = self._transcribe_float(audio_float32)
            latency_ms = (time.perf_counter() - t0) * 1000.0

            predicted_cmd = self.matcher.match(transcript)
            is_correct = int(predicted_cmd == expected_cmd)
            rtf = (latency_ms / 1000.0) / duration_sec if duration_sec > 0 else 0.0

            logger.info(
                "[Whisper %d/%d] Ucap '%s' (%s #%d) | %.2f ms | Teks: '%s' -> %s",
                idx,
                len(samples),
                spoken_word,
                expected_cmd,
                trial,
                latency_ms,
                transcript,
                predicted_cmd,
            )

            results.append(
                {
                    "model": "faster-whisper-tiny-int8",
                    "percobaan_ke": trial,
                    "perintah_target": expected_cmd,
                    "kata_diucapkan": spoken_word,
                    "durasi_audio_detik": round(duration_sec, 2),
                    "transkripsi_mentah": transcript,
                    "prediksi_perintah": predicted_cmd,
                    "akurasi_benar": is_correct,
                    "model_load_ms": round(self.load_time_ms, 2),
                    "inference_latency_ms": round(latency_ms, 2),
                    "real_time_factor": round(rtf, 4),
                }
            )

        return results


class CsvExporter:
    """Menyimpan hasil benchmark ke file CSV yang terstruktur."""

    FIELDNAMES = [
        "model",
        "percobaan_ke",
        "perintah_target",
        "kata_diucapkan",
        "durasi_audio_detik",
        "transkripsi_mentah",
        "prediksi_perintah",
        "akurasi_benar",
        "model_load_ms",
        "inference_latency_ms",
        "real_time_factor",
    ]

    @classmethod
    def export(cls, rows: list[dict[str, Any]], output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=cls.FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)
        logger.info("Hasil benchmark berhasil diekspor ke: %s", output_path)


def main() -> None:
    cfg = BenchmarkConfig()
    recorder = LiveMicRecorder(
        sample_rate=cfg.sample_rate,
        duration_sec=cfg.duration_sec,
        target_peak=cfg.target_peak,
    )

    try:
        samples = recorder.record_all_trials(pause_sec=cfg.pause_between_takes_sec)

        vosk_runner = VoskBenchmarkRunner(
            sample_rate=cfg.sample_rate,
            warmup_runs=cfg.warmup_runs,
        )
        vosk_results = vosk_runner.run(samples, duration_sec=cfg.duration_sec)

        whisper_runner = WhisperBenchmarkRunner(warmup_runs=cfg.warmup_runs)
        whisper_results = whisper_runner.run(samples, duration_sec=cfg.duration_sec)

        all_results = vosk_results + whisper_results
        CsvExporter.export(all_results, cfg.output_csv)

    except Exception as exc:
        logger.exception("Benchmark gagal dijalankan: %s", exc)


if __name__ == "__main__":
    main()
