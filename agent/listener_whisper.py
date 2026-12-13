import logging
from config.setting import Listener_Whisper_Config
from faster_whisper import WhisperModel
import sounddevice as sd
import time

logger = logging.getLogger(__name__)


class Listener_Whisper:
    def __init__(self):
        self.listener_Whisper_Config = Listener_Whisper_Config()
        """semua konfigurasi tersedia didalam file setting, harap baca kembali pada file tersebut."""

    def load_model(self):
        """
        Tugas: load model Whisper ke memori
        Dipisah dari __init__ supaya loading model (yang lambat, ~5-10 detik)
        tidak terjadi saat object dibuat, tapi saat kamu eksplisit siap"""
        obj = self.listener_Whisper_Config

        logger.info("Loading model whisper dari '%s'...", obj.config_model)
        self.model = WhisperModel(
            obj.config_model["model_size_or_path"],
            device=obj.config_model["device"],
            compute_type=obj.config_model["compute_type"],
        )

        logger.info("Model berhasil di-load.")

    def rekam(self):
        if self.model is None:
            raise RuntimeError("Model belum di-load. Panggil load_model() dulu.")
        """
        Tugas: rekam audio dari microphone selama self.durasi detik
        Return: numpy array berisi data audio mentah"""
        try:
            logger.info(
                "Mendengarkan selama %s detik...",
                self.listener_Whisper_Config.conf["durasi"],
            )
            audio = sd.rec(
                self.listener_Whisper_Config.con_rekam,
                samplerate=self.listener_Whisper_Config.conf["sample_rate"],
                channels=1,
                dtype=self.listener_Whisper_Config.conf["dtype"],
            )
            # adalah fungsi untuk merekam
            sd.wait()  # adalah fungsi untuk MENUNGGU sampai rekaman selesai
            # (tanpa sd.wait(), kode lanjut duluan sebelum rekaman selesai)
            logger.info("Rekaman selesai.")

            return audio

        except Exception as e:
            logger.error(
                "Error tidak terduga saat merekam audio: %s", str(e), exc_info=True
            )
            raise

    def transkripsi(self, audio):
        """
        Tugas: kirim audio ke Whisper, dapat teks balik
        Parameter audio: numpy array dari rekam()

        Hint: model.transcribe() butuh audio dalam bentuk 1D float32 array
        Coba cek: apakah output sd.rec() langsung 1D, atau perlu di-flatten?
        (Hint kedua: sd.rec() untuk mono audio menghasilkan shape (N, 1),
         bukan (N,) — ada method numpy untuk mengubah ini)
        """
        if self.model is None:
            raise RuntimeError("Model belum di-load. Panggil load_model() dulu.")

        segments, info = self.model.transcribe(
            audio.flatten(), **self.listener_Whisper_Config.transcribe
        )

        teks = ""

        for segment in segments:
            teks += segment.text
        logger.info("Hasil transkripsi: '%s'", teks)
        return teks.strip().lower()

    def dengarkan(self):
        """
        Tugas: gabungkan rekam() + transkripsi() jadi satu pipeline
        Return: string teks hasil transkripsi, sudah di-strip & lowercase
                supaya mudah dibandingkan di commander.py nanti

        Ini method yang akan dipanggil dari luar class ini
        """

        time.time()
        audio = self.rekam()
        time.time()

        time.time()
        teks = self.transkripsi(audio)
        time.time()

        # filter halusinasi umum Whisper
        halusinasi = self.listener_Whisper_Config.halusinasi

        for frasa in halusinasi:
            if frasa in teks:
                logger.warning("Halusinasi terdeteksi, diabaikan: '%s'", teks)
                return ""  # kembalikan string kosong supaya commander skip
        return teks
