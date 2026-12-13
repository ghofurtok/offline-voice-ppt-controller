import logging
from agent.listener_whisper import Listener_Whisper
from config.setting import ListenerConfig
from config.setting import keyword
from utils.file_finder import PptxFinder  # sesuaikan path import-nya
from agent.controller import PengontrolPpt
from agent.listener import Listener
from agent.commander import Commander
from config.setting import validasi_path, validasi_model

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)  # supaya logger.info() muncul di terminal


def main():
    # 1. Cari file presentasi
    validasi_path()
    finder = PptxFinder()
    file_path = finder.find_by_keyword(keyword)
    if file_path is None:
        logger.error("File tidak ditemukan, program berhenti.")
        return
    logger.info("File ditemukan: %s", file_path)
    # 2. Buka PowerPoint & mulai slideshow
    controller = PengontrolPpt()
    controller.menghubungkan(str(file_path))
    controller.buka_slideshow()

    # 3. Load model suara
    validasi_model()
    listener = Listener()
    listener.load_model()

    # 4. Buat commander
    commander = Commander(controller)

    # 5. Loop utama — terus dengarkan sampai ada perintah "keluar"
    logger.info("Agent siap! Mulai bicara...")
    while True:

        teks = listener.dengarkan()
        print(f"DEBUG teks: '{teks}'")

        if "keluar" in teks or "exit" in teks:
            logger.info("Perintah keluar diterima.")
            controller.logout()
            controller.close()
            break

        commander.proses(teks)


if __name__ == "__main__":
    main()
