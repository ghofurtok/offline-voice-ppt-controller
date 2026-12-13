# Voice-Controlled Slide Presentation Agent
project ini untuk menyelesaikan masalah saat presentasi harus manual untuk memindahkan slide,
dengan project ini diharapkan dapat menyelesaikan masalah tersebut, dan project ini bagus untuk
mahasiswa atau dosen yang sedang mengajar, atau pekerja yang mengandalkan presentasi dari microsoft

## Status
dipakai di sidang akhir S1, dan hanya berjalan di windows

## Keterbatasan
- slide masih suka menyasar, artinya terkadang tidak sesuai perintah
- persentase akurasi belum diukur secara sistematis. 
- model vosk sering salah dengar, dan faster-whisper sering mengeluarkan halusinasi.
- saat dijalankan oleh model seperti faster-whisper processing akan terasa sangat lambat, ini dipengaruhi oleh jenis hardware.
- project belum pernah diuji di hardware lain, masih diuji di ASUS A43s
- hanya berlaku di windows + powerpoint saja
- daftar kata dikumpulkan secara empiris, dan bisa memicu false positive
- lompat slide hanya terbatas pada sampai slide 19

## Fitur / Perintah Suara
- **Maju:** "Next",  "next slide".
- **Mundur** "Back", "previous".
- **Keluar** "Logout".
- **Lompat Slide Langsung:** berpindah slide secara langsung dengan rentang slide 1-19, cek rentang di config

Kata berbahasa Indonesia tidak dikenali langsung oleh model Inggris, tetapi diterima lewat daftar variasi salah dengar di `config/setting.py`
## Cara Kerja
input suara -> filter -> Vosk -> pencocokan -> kontrol PowerPoint
- **Filter:** Menggunakan *high-pass filter* (memangkas frekuensi rendah 300 Hz untuk meredam dengung kipas/ruangan) serta *volume/RMS gate* untuk membuang audio hening atau kebisingan latar pelan sebelum diproses ke model.
- **Pencocokan:** Menggunakan `rapidfuzz` yang dipasangkan dengan daftar variasi salah dengar (*phonetic/spelling variations*), karena model Vosk Bahasa Inggris berukuran kecil kerap menyalin kata perintah menjadi kata lain yang bunyinya mirip.

## Mengapa Vosk (bukan Whisper)
Vosk dipilih karena mampu memberikan respons lebih cepat pada perangkat tanpa GPU khusus, sedangkan model berbasis Whisper memiliki jeda pemrosesan yang terlalu lambat untuk kontrol slide real-time dan rentan memunculkan teks halusinasi saat menerima sinyal audio bervolume rendah.

## Persyaratan
- **Sistem Operasi dan Aplikasi:** Windows dengan Microsoft PowerPoint terpasang (dikendalikan melalui `pywin32` / COM automation).
- **aplikasi mikrofon:** mikrofon (laptop atau headset; WO Mic opsional)
- **Python:** Python 3.10 atau lebih baru (`python --version`).
- **Dependensi Sistem (khusus komponen audio di Linux):** Membutuhkan pustaka sistem `portaudio` (`libportaudio2` / `portaudio`) agar `sounddevice` dapat mengakses mikrofon.
- **NOTE** untuk Linux hanya berguna untuk skrip eksperimen, karena Linux tidak menyediakan package microsoft presentasi.


## Instalasi
```
git clone https://github.com/ghofurtok/offline-voice-ppt-controller.git
cd offline-voice-ppt-controller
pip install -r requirements.txt 
```
1. unduh vosk-model-small-en-us-0.15 dari [unduh model Vosk](https://alphacephei.com/vosk/models). 
2. ekstrak ke `models/`
3. periksa: `models/vosk-model-small-en-us-0.15/` harus berisi folder **am**, **conf**, **graph**, **ivector**.
   Jika di dalamnya masih ada folder lagi dengan nama yang sama (sering terjadi di Windows
   saat memakai "Extract All"),
   - pilihan 1: pindahkan vosk-model-small-en-us-0.15`/vosk-model-small-en-us-0.15` ke folder `models/`, dan hapus folder luarnya yang sudah kosong. hasil akhirnya adalah `models/vosk-model-small-en-us-0.15`, berisi am, conf, graph, ivector. 
   - pilihan 2: ganti variable `ALAMAT_MODEL_VOSK` di `.env` menjadi `models/vosk-model-small-en-us-0.15/vosk-model-small-en-us-0.15`.
4. Buat folder `file/` dan taruh file presentasi di dalamnya.   
5. (opsional)  Salin `.env.example` menjadi `.env` jika folder *file* tidak diisi, atau file presentasi dipertahankan didalam folder pribadi.
6. kalau ada beberapa .pptx dan KATAKUNCI_PPT kosong, program menampilkan peringatan dan berhenti, pengguna harus mengisi KATAKUNCI_PPT di .env.

## Menjalankan
```
python main.py
```

## Eksperimen
- eksperimen/ berisi skrip kalibrasi dan perbandingan Vosk vs faster-whisper.
- Angka benchmark belum dipublikasikan karena rekaman uji belum valid.
- **Jalur Whisper bersifat opsional:** library terpasang lewat requirements.txt;
  model "tiny" diunduh otomatis saat pertama kali dijalankan, jadi butuh internet satu kali.

## Rencana yang akan datang
- Pilih file otomatis / daftar pilihan
- Port ke Linux
- Rekam ulang benchmark
- debugging pada keterbatasan
