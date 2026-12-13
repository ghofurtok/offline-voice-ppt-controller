# kalibrasi_threshold.py — jalankan sekali saja
import sounddevice as sd
import numpy as np

print("=== KALIBRASI THRESHOLD ===")

# test 1: diam saja (noise background)
print("\n1. DIAM selama 3 detik (jangan bicara)...")
audio = sd.rec(int(3 * 16000), samplerate=16000, channels=1, dtype="int16")
sd.wait()
rms_diam = np.sqrt(np.mean((audio.astype(np.float32) / 32768.0) ** 2))
print(f"   RMS saat DIAM: {rms_diam:.4f}")

# test 2: bicara normal
print("\n2. Bicara 'slide next' selama 3 detik...")
audio = sd.rec(int(3 * 16000), samplerate=16000, channels=1, dtype="int16")
sd.wait()
rms_bicara = np.sqrt(np.mean((audio.astype(np.float32) / 32768.0) ** 2))
print(f"   RMS saat BICARA: {rms_bicara:.4f}")

# rekomendasi threshold
threshold = (rms_diam + rms_bicara) / 2
print(f"\n=== REKOMENDASI THRESHOLD: {threshold:.4f} ===")
print(f"Gunakan nilai ini di cek_ada_suara(threshold={threshold:.4f})")
