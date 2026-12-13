import logging
from config.setting import comanderconfig
from rapidfuzz import process, fuzz

logger = logging.getLogger(__name__)


class Commander:
    def __init__(self, controller):
        self.controller = controller  # instance PengontrolPpt dari main.py

        # mapping kategori → aksi (lambda ke method controller)
        self.aksi = {
            "next": lambda: self.controller.slide_maju(),
            "back": lambda: self.controller.slide_mundur(),
            "log out": lambda: self.controller.logout(),
            **{
                f"slide_{i}": (lambda n: lambda: self.controller.slide_loncat(n))(i)
                for i in range(1, 20)
            },
        }

        # ambil daftar kata dari config
        self.kata = comanderconfig.kata
        #           ↑ {"next": [...], "mundur": [...], "keluar": [...]}

    def proses(self, teks):
        if not teks:
            return False

        logger.info("Memproses teks: '%s'", teks)

        # LANGKAH 1: cari skor kecocokan untuk SETIAP kategori
        skor_per_kategori = {}

        for kategori, daftar_kata in self.kata.items():
            # extractOne: bandingkan teks dengan SEMUA kata di daftar_kata
            # return: (kata_terbaik, skor, index) atau None
            hasil = process.extractOne(
                teks,  # ← teks dari Whisper
                daftar_kata,  # ← list kata kunci kategori ini
                scorer=fuzz.WRatio,  # WRatio lebih toleran untuk typo
            )
            if hasil:
                skor_per_kategori[kategori] = hasil[1]  # simpan skornya saja
                logger.debug("Kategori '%s' skor: %s", kategori, hasil[1])

        if not skor_per_kategori:

            logger.warning("Tidak ada kecocokan untuk: '%s'", teks)

            return False

        # LANGKAH 2: ambil kategori dengan skor TERTINGGI
        kategori_terbaik = max(skor_per_kategori, key=skor_per_kategori.get)
        skor_terbaik = skor_per_kategori[kategori_terbaik]

        # LANGKAH 3: threshold — jangan eksekusi kalau skor terlalu rendah
        THRESHOLD = 80  # 0-100, makin tinggi makin ketat

        if skor_terbaik < THRESHOLD:

            logger.warning(
                "Skor terlalu rendah (%s < %s) untuk: '%s'",
                skor_terbaik,
                THRESHOLD,
                teks,
            )

            return False

        # LANGKAH 4: eksekusi aksi yang sesuai
        logger.info(
            "Perintah '%s' cocok (skor: %s)! Mengeksekusi...",
            kategori_terbaik,
            skor_terbaik,
        )

        self.aksi[kategori_terbaik]()
        return True
