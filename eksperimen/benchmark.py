import csv
import json
import re
import statistics
import time
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from vosk import KaldiRecognizer, Model

"""file ini berisi tentang percobaan untuk melihat berapa lama waktu yang diperlukan
untuk setiap model memproses setiap perintah dan membandingkan akurasi disetiap perintah
di audio yang sama supaya adil"""

# konfigurasi model (ubah sesuai kebutuhan) ----------
VOSK_PATH = "models/vosk-model-small-en-us-0.15/"  # sesuaikan path
WHISPER_SIZE = "tiny"
SAMPLE_RATE = 16000
DURASI = 3  # detik per rekaman
PERINTAH = ["next", "back", "stop"]
PENGULANGAN = 10  # 3 perintah x 10 = 30 sampel
GRAMMAR = json.dumps(PERINTAH + ["[unk]"])  # sama seperti di agent

# untuk merekam semua sample
sampel = []  # list of (perintah_yang_diharapkan, audio_int16)
print(f"Akan merekam {len(PERINTAH) * PENGULANGAN} sampel, @{DURASI} detik.")
input("Tekan ENTER untuk mulai...")

for i in range(PENGULANGAN):
    for kata in PERINTAH:
        input(f"[{i+1}/{PENGULANGAN}] Tekan ENTER lalu ucapkan: '{kata}'")
        audio = sd.rec(
            int(DURASI * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="int16"
        )
        sd.wait()
        sampel.append((kata, audio.copy()))

# ---------- 2. LOAD MODEL (waktu load juga diukur) ----------
t0 = time.perf_counter()
vosk_model = Model(VOSK_PATH)
waktu_load_vosk = time.perf_counter() - t0

t0 = time.perf_counter()
whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")
waktu_load_whisper = time.perf_counter() - t0


# fungsi transkripsi
def bersihkan(teks):
    # lowercase + buang tanda baca supaya perbandingan adil
    return re.sub(r"[^a-z ]", "", teks.lower()).strip()


def transkripsi_vosk(audio_int16):
    rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)  # recognizer baru per sampel
    rec.SetGrammar(GRAMMAR)
    t = time.perf_counter()
    rec.AcceptWaveform(audio_int16.tobytes())
    teks = json.loads(rec.FinalResult()).get("text", "")
    return bersihkan(teks), time.perf_counter() - t


def transkripsi_whisper(audio_int16):
    audio = np.ascontiguousarray(audio_int16.squeeze().astype(np.float32) / 32768.0)
    t = time.perf_counter()
    segments, _ = whisper_model.transcribe(
        audio, language="en", beam_size=1, temperature=0.0
    )
    teks = " ".join(s.text for s in segments)  # generator: HARUS dikonsumsi di sini
    return bersihkan(teks), time.perf_counter() - t


# warm-up: panggilan pertama selalu lebih lambat, jangan ikut dihitung
transkripsi_whisper(sampel[0][1])
transkripsi_vosk(sampel[0][1])

# jalankan benchmark
hasil = {"vosk": [], "whisper": []}
baris_csv = []

for harapan, audio in sampel:
    for nama, fungsi in (("vosk", transkripsi_vosk), ("whisper", transkripsi_whisper)):
        teks, waktu = fungsi(audio)
        benar = harapan in teks.split()  # kata harapan harus muncul
        hasil[nama].append((waktu, benar))
        baris_csv.append([nama, harapan, teks, round(waktu, 4), benar])

# laporan
print("\n===== HASIL =====")
print(
    f"Load model  | Vosk: {waktu_load_vosk:.2f}s | "
    f"Whisper: {waktu_load_whisper:.2f}s"
)
for nama, data in hasil.items():
    waktu = [w for w, _ in data]
    akurasi = sum(b for _, b in data) / len(data) * 100
    print(
        f"{nama:8s} | n={len(data)} | "
        f"rata2 {statistics.mean(waktu):.3f}s | "
        f"median {statistics.median(waktu):.3f}s | "
        f"min {min(waktu):.3f}s | max {max(waktu):.3f}s | "
        f"akurasi {akurasi:.1f}%"
    )

# simpan mentahnya sebagai bukti
with open("benchmark_hasil_versi_warkop.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["model", "diharapkan", "terdeteksi", "waktu_s", "benar"])
    w.writerows(baris_csv)
print("\nData mentah disimpan di benchmark_hasil.csv")
