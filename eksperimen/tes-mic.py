# tes-mic.py - dengan aba-aba, ukur volume diam vs bicara
import numpy as np
import sounddevice as sd
from scipy.io import wavfile

SAMPLE_RATE = 16000
DURASI = 3
DEVICE = None  # ganti angka kalau mau pilih mic tertentu


def rekam_dan_ukur(label):
    input(f"\nTekan ENTER, lalu {label} selama {DURASI} detik...")
    print(">>> MEREKAM SEKARANG!")
    audio = sd.rec(
        int(DURASI * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16",
        device=DEVICE,
    )
    sd.wait()
    wavfile.write(f"tes_{label.split()[0].lower()}.wav", SAMPLE_RATE, audio)
    # cetak puncak volume juga, bukan cuma rata-rata
    print("puncak:", np.abs(audio).max())
    print(">>> selesai.")
    return np.abs(audio).mean()


diam = rekam_dan_ukur("DIAM (jangan bicara)")
bicara = rekam_dan_ukur("BICARA ('next slide')")

print(f"\nvolume diam   : {diam:.1f}")
print(f"volume bicara : {bicara:.1f}")
print(f"rasio bicara/diam: {bicara / max(diam, 1):.1f}x")
