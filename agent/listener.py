import json
import sounddevice as sd
from scipy.signal import butter, sosfilt
import logging
from config.setting import ListenerConfig
from vosk import Model, KaldiRecognizer
import numpy as np

logger = logging.getLogger(__name__)


class Listener:
    def __init__(self):
        self.listener_config = ListenerConfig()

        """semua konfigurasi tersedia didalam file setting, harap baca kembali pada file tersebut."""

    def load_model(self):
        """

        Tugas: load model VOSK ke memori
        Dipisah dari __init__ supaya loading model (yang lambat, ~5-10 detik)
        tidak terjadi saat object dibuat, tapi saat kamu eksplisit siap

        """

        obj = self.listener_config

        logger.info(
            "Loading model Vosk dari '%s'...", self.listener_config.config["model_path"]
        )

        self.model = Model(model_path=obj.config["model_path"])

        self.recognizer = KaldiRecognizer(self.model, obj.config["sample_rate"])

    def rekam(self):
        if self.recognizer is None:
            raise RuntimeError("Model belum di-load. Panggil load_model() dulu.")
        """
        Tugas: rekam audio dari microphone selama self.durasi detik
        Return: numpy array berisi data audio mentah"""
        try:
            logger.info(
                "Mendengarkan selama %s detik...", self.listener_config.config["durasi"]
            )
            audio = sd.rec(
                self.listener_config.conf_rekam,
                samplerate=self.listener_config.config["sample_rate"],
                channels=1,
                dtype=self.listener_config.config["dtype"],
            )
            # adalah fungsi untuk merekam
            sd.wait()  # adalah fungsi untuk MENUNGGU sampai rekaman selesai
            # (tanpa sd.wait(), kode lanjut duluan sebelum rekaman selesai)
            logger.info("Rekaman selesai.")

            return audio

        except Exception as e:
            logger.error(
                "Error tidak terduga saat proses merekam: %s", str(e), exc_info=True
            )
            raise

    def transkripsi(self, audio):
        """
        Tugas: kirim audio ke VOSK, dapat teks balik
        Parameter audio: numpy array dari rekam()

        Hint: model.transcribe() butuh audio dalam bentuk 1D float32 array
        Coba cek: apakah output sd.rec() langsung 1D, atau perlu di-flatten?
        (Hint kedua: sd.rec() untuk mono audio menghasilkan shape (N, 1),
         bukan (N,) — ada method numpy untuk mengubah ini)
        """
        if self.recognizer is None:
            raise RuntimeError("Model belum di-load. Panggil load_model() dulu.")
        audio_float = audio.astype(np.float32) / 32768.0

        noise_sample = audio_float[
            : int(0.5 * self.listener_config.config["sample_rate"])
        ]

        # sosfilt lebih stabil dari filtfilt untuk audio pendek
        nyquist = self.listener_config.config["sample_rate"] / 2
        cutoff = 300 / nyquist
        sos = butter(2, cutoff, btype="high", output="sos")
        audio_bersih = np.asarray(sosfilt(sos, audio_float))

        # konversi balik ke int16 untuk Vosk
        audio_int16 = (audio_bersih * 32768.0).astype(np.int16)
        audio_bytes = audio_int16.tobytes()

        self.recognizer.AcceptWaveform(audio_bytes)

        hasil = json.loads(self.recognizer.FinalResult())
        teks = hasil.get("text", "")

        logger.info("Hasil transkripsi: '%s'", teks)
        return teks.strip().lower()

    def cek_ada_suara(self, audio, threshold=0.0507):
        """
        Cek apakah audio mengandung suara yang cukup keras
        threshold: 0.0-1.0, makin tinggi makin ketat
                   0.02 = suara harus minimal 2% dari volume maksimal
        """
        audio_float = audio.astype(np.float32) / 32768.0

        # RMS (Root Mean Square) = ukuran energi/volume rata-rata audio
        rms = np.sqrt(np.mean(audio_float**2))

        logger.debug("Volume RMS: %.4f (threshold: %.4f)", rms, threshold)

        return rms > threshold

    def dengarkan(self):
        """
        Tugas: gabungkan rekam() + transkripsi() jadi satu pipeline
        Return: string teks hasil transkripsi, sudah di-strip & lowercase
                supaya mudah dibandingkan di commander.py nanti

        Ini method yang akan dipanggil dari luar class ini
        """

        audio = self.rekam()

        # CEK VOLUME DULU sebelum kirim ke Vosk
        if not self.cek_ada_suara(audio, threshold=0.0507):
            logger.debug("Volume terlalu rendah, diabaikan.")
            return ""  # skip, tidak proses

        teks = self.transkripsi(audio)

        halusinasi = self.listener_config.halusinasi

        for frasa in halusinasi:
            if frasa in teks:
                logger.warning("Halusinasi terdeteksi, diabaikan: '%s'", teks)

                return ""  # kembalikan string kosong supaya commander skip

        return teks
