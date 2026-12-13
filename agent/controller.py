import win32com.client
import logging
import pywintypes
from pathlib import Path
from config.setting import buka_apps
import time

logger = logging.getLogger(__name__)


class PengontrolPpt:
    def __init__(self):
        self.app = None
        self.presentation = None

    def _eksekusi(self, aksi):
        if self.presentation is None:
            logger.warning("Belum ada presentasi yang terbuka!")
            return None
        try:
            return aksi()
        except pywintypes.com_error as error:
            hr, msg, exc, arg = error.args
            logger.error(f"Terjadi kesalahan pada PowerPoint COM: {msg} (Kode: {hr})")
            if exc:
                logger.info(f"Detail deskripsi dari Office: {exc[2]}")
            raise

    def menghubungkan(self, file_path):
        if not Path(file_path).exists():
            raise FileNotFoundError(f"File tidak ditemukan: {file_path}")
        try:
            self.app = win32com.client.dynamic.Dispatch(buka_apps)
            self.app.Visible = True
            self.presentation = self.app.Presentations.Open(file_path)
            return self.presentation
        except pywintypes.com_error as error:
            hr, msg, exc, arg = error.args
            detail = exc[2] if exc else msg
            logger.error(
                "Gagal membuka '%s'. Detail dari Office: %s (HRESULT: %s). "
                "Pastikan file tidak corrupt dan PowerPoint sudah terinstall.",
                file_path,
                detail,
                hr,
            )
            raise
        except Exception as e:
            logger.error(f"Terjadi error tidak terduga: {e}")
            raise

    def buka_slideshow(self):
        hasil = self._eksekusi(lambda: self.presentation.SlideShowSettings.Run())
        time.sleep(0.5)

        return hasil

    def slide_maju(self):

        return self._eksekusi(lambda: self.presentation.SlideShowWindow.View.Next())

    def slide_mundur(self):

        return self._eksekusi(lambda: self.presentation.SlideShowWindow.View.Previous())

    def slide_loncat(self, nomor_halaman: int):

        return self._eksekusi(
            lambda: self.presentation.SlideShowWindow.View.GotoSlide(nomor_halaman)
        )

    def logout(self):

        return self._eksekusi(lambda: self.presentation.SlideShowWindow.View.Exit())

    def close(self):
        try:
            if self.presentation is not None:
                self.presentation.Close()

            if self.app is not None:
                self.app.Quit()
        except pywintypes.com_error as error:
            hr, msg, exc, arg = error.args
            detail = exc[2] if exc else msg
            logger.error("Gagal menutup PowerPoint: %s", detail)
            raise
        finally:
            # finally selalu jalan, bahkan kalau ada exception
            # supaya self.app & self.presentation di-reset
            # meskipun Close()/Quit() gagal sekalipun
            self.app = None
            self.presentation = None
