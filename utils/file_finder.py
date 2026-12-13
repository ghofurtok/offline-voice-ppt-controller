from os import name
from os.path import join

from config.setting import DATA_DIR
from config.setting import PptxFinderConfig
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class PptxFinder:
    def __init__(self):
        self.obj_path = PptxFinderConfig()

    def find_all(self):
        logger.info("pencarian folder ppt dimulai...")
        obj = self.obj_path
        if not Path(DATA_DIR).exists():
            raise FileNotFoundError(f"Folder tidak ditemukan: {obj}")
        if not Path(DATA_DIR).is_dir():
            raise NotADirectoryError(f"Input harus folder, bukan file: {obj}")

        files = [
            f
            for f in Path(DATA_DIR).rglob(obj.format)
            if f.is_file() and not f.name.startswith("~$")
        ]

        logger.info("Jumlah file ditemukan: %s", len(files))
        return files

    def find_by_keyword(self, keyword):
        logger.info("Memulai mencari file: %s", keyword)

        try:
            files = self.find_all()

            if not keyword:
                if len(files) == 0:
                    logger.warning(
                        "tidak ada file presentasi didalam: %s. isi KATAKUNCI_PPT di .env",
                        DATA_DIR,
                    )
                    return None
                elif len(files) == 1:
                    logger.info("satu file presentasi ditemukan: '%s'", files[0].name)
                    return files[0]
                else:
                    logger.warning(
                        "ada %d file ditemukan dalam %s: %s. isi KATAKUNCI_PPT di .env.",
                        len(files),
                        DATA_DIR,
                        ", ".join(f.name for f in files),
                    )
                    return None

            matched = [f for f in files if keyword in f.name]
            if not matched:
                logger.warning("Tidak ada file yang cocok dengan keyword: %s", keyword)
                return None

            read = max(matched, key=lambda f: f.stat().st_mtime)

            return read

        except Exception as e:
            logger.error(
                "Error tidak terduga saat membaca file presentasi: %s",
                str(e),
                exc_info=True,
            )
            raise
