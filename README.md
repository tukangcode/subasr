# SubASR

Subtitle offline untuk Windows, Linux, dan Android Termux ARM64. Fork ringan dari
[Subgen 0.5.5](https://github.com/tukangcode/subgen/tree/115f72c917e3fd87c49bb8f11ce14c4043873be3)
dengan [TinyASR](https://github.com/dkaraush/tinyasr) di CPU. Bahasa default Indonesia.
Bahasa dapat dipilih manual atau dideteksi
sekali per file atau sesi. Audio tetap di perangkat.

**v0.2.0 eksperimental** · Web Studio, CLI dan menu terminal · SRT, WebVTT, ASS,
LRC, JSON dengan waktu per kata dan TXT berparagraf. Fokus pada ucapan.
Belum ada terjemahan, pemisahan vokal, identifikasi pembicara atau worker GPU.

## Web Studio

Setelah setup atau setelah mengekstrak paket dari [Actions](https://github.com/tukangcode/subasr/actions/workflows/check.yml?query=branch%3Av0.2),
jalankan `python -m subasr gui` atau klik `launch_gui.bat` di Windows.
Di Termux, jalankan `python -m subasr gui --no-browser`, lalu buka
[127.0.0.1:8765](http://127.0.0.1:8765/) di Chrome pada HP yang sama.
Gunakan `--port 8766` bila port terpakai. Tutup server dengan Ctrl+C.

1. Pilih **File media** atau **Mikrofon**. Mode file memakai FFmpeg dan
   salinan sementara di perangkat (maksimal 8 GiB). Untuk file besar, gunakan
   CLI agar tidak memerlukan ruang untuk salinan. Pemutar hanya dapat meninjau
   codec yang didukung browser.
2. Pilih bahasa atau **Otomatis**. TinyLID mencari di antara bahasa yang
   terpasang. Paket bawaan hanya Indonesia dan Melayu. Pasang paket tambahan
   via **Kelola model** sebelum memproses bahasa lain. Untuk rekaman campuran,
   pecah per bahasa. Skor adalah peluang relatif terhadap kandidat.
3. Aktifkan TinyPar untuk batas paragraf dan baris pada teks panjang. Isi
   judul, deskripsi atau istilah khusus untuk memberi konteks pada pengenalan.
4. Untuk siaran langsung, tekan **Mulai merekam** dan izinkan akses mikrofon.
   Biarkan tab aktif. Studio menggunakan AudioWorklet mono 16 kHz di browser,
   mengirim potongan 200 ms ke server lokal. TinyLID perlu beberapa detik
   ucapan. Teks ungu masih bisa berubah. Silero VAD menyaring jeda untuk
   deteksi bahasa, TinyASR mendeteksi akhir giliran dan memproses ulang
   ujaran dengan konteks penuh. Tekan **Hentikan & proses** untuk finalisasi.
   Suara mikrofon tidak disimpan sebagai file. Mode hemat CPU tersedia di sini.
5. Di **Subtitle**, klik nomor untuk memutar media dari waktu tersebut.
   Sunting waktu mulai, akhir (detik) dan teks. **Transkrip** menampilkan
   teks lengkap. Pilih format dan **Unduh** sebelum menutup halaman.
   Mengedit baris menghapus waktu per kata di baris itu dan membuat TXT
   mengikuti susunan baris hasil edit. Studio tidak menyimpan riwayat.

Server hanya mendengarkan di loopback. Satu pekerjaan aktif pada satu waktu.
Hanya instalasi model yang membutuhkan internet. Jika memperbarui dari v0.1,
jalankan ulang `python -m subasr setup id` untuk mengambil TinyLID dan TinyPar.

## Mulai cepat

Jalankan dari folder proyek. Python 3.10+ dan FFmpeg diperlukan. Jika menggunakan
artefak Windows atau Linux dari Actions yang sudah memuat model Indonesia–Melayu,
langsung jalankan `python -m subasr doctor id` lalu `python -m subasr tui`.
Di Linux gunakan `python3` bila perintah `python` tidak tersedia.
Artefak Linux ditujukan untuk Ubuntu seversi runner atau yang kompatibel.
Untuk Android ARM64, unduh artefak **SubASR-Termux-arm64-id-ms** dari
[Actions](https://github.com/tukangcode/subasr/actions/workflows/check.yml)
setelah build sukses. Paket ini sudah berisi library Android dan model, sehingga
untuk bahasa Indonesia dan Melayu cukup pasang Python dan FFmpeg.

```bash
termux-setup-storage
pkg install python ffmpeg unzip
mkdir -p ~/subasr-portable
cd ~/subasr-portable
unzip ~/storage/downloads/SubASR-Termux-arm64-id-ms.zip
python -m subasr doctor id
python -m subasr tui
```

Gunakan direktori baru setiap kali mencoba versi lain. Paket ARM64 dibuat dengan
Android NDK dan diperiksa arsitektur serta simbolnya di CI. Uji pada perangkat
masih diperlukan.

Setup dari source memerlukan Git, Rust stable terbaru (Cargo, edisi 2024),
dan linker C. Setup mengambil kode TinyASR serta model terpilih dari GitHub.
Tidak perlu pip, PyTorch, CUDA, atau API key. Siapkan koneksi untuk setup pertama
dan penambahan bahasa. Git perlu mendukung partial clone agar hemat kuota.

### Windows x64

Pasang Python, Git, FFmpeg, [Rustup](https://rustup.rs/) dan Visual Studio Build
Tools dengan **Desktop development with C++** serta Windows SDK. Buka ulang
PowerShell setelah instalasi.

```powershell
git clone -b v0.2 https://github.com/tukangcode/subasr.git
cd subasr
.\setup_windows.bat id
.\subasr.bat
```

Bisa juga klik dua kali `setup_windows.bat`, lalu `subasr.bat`. Jika FFmpeg
belum ada di PATH, taruh `ffmpeg.exe` di `_runtime` dalam folder proyek.

### Linux

Contoh Ubuntu/Debian dengan Rust stable dari [rustup.rs](https://rustup.rs/).

```bash
sudo apt install python3 git ffmpeg build-essential
git clone -b v0.2 https://github.com/tukangcode/subasr.git
cd subasr
bash setup_linux.sh id
python3 -m subasr tui
```

### Termux ARM64

Gunakan folder home Termux untuk kode dan runtime. Simpan media di penyimpanan
bersama. Izinkan akses ketika Android meminta.

```bash
termux-setup-storage
pkg update
pkg install git
cd ~
git clone -b v0.2 https://github.com/tukangcode/subasr.git
cd subasr
bash termux/setup.sh id
python -m subasr run ~/storage/downloads/video.mp4 -l id -f srt,vtt -o ~/storage/downloads
```

Script memasang Python, FFmpeg, Rust, Clang dan Git melalui pkg. Kompilasi memakai
satu job untuk menghemat RAM. Jika memori terbatas, tutup aplikasi lain saat build.
Library Linux desktop tidak kompatibel dengan Android.

## Contoh CLI

```sh
python -m subasr languages
python -m subasr gui
python -m subasr detect rapat.wav
python -m subasr run rapat.wav -l auto --candidates id,ms --title "Kiwix" -f srt,txt,json
python -m subasr run konser.mp4 --no-para --caption "Judul konser"
python -m subasr setup id ms en ja
python -m subasr doctor id
python -m subasr run "film pendek.mp4" -f all
python -m subasr run satu.mkv dua.mp3 -l en -f srt,json -o output
python -m subasr run rekaman.m4a --threads 1 --beam 1
```

- `id` dan `ms` berbagi satu paket. Gunakan `-l ms` untuk Melayu.
- Default memakai 2 thread dan beam 4. Beam 1 lebih ringan.
- FFmpeg membaca track audio pertama secara bertahap dalam PCM mono 16 kHz.
  Waktu dihitung dari awal audio. Periksa sinkronisasi jika video memiliki offset audio.
- Subtitle disimpan di sebelah media dengan nama dasar yang sama. Tambahkan
  `--force` untuk mengganti hasil lama. Jika satu file gagal, batch berhenti.
- `doctor` memuat model dan memproses satu detik hening. Cek hasil pada
  rekaman nyata untuk menilai akurasi, terutama percakapan campur bahasa.
- Hapus `_runtime` untuk mengosongkan cache termasuk FFmpeg lokal bila ada.
  Untuk membangun ulang library dan mengekstrak ulang model, jalankan
  `python -m subasr setup id --rebuild`.

## Pengujian

`python -m unittest discover -s tests -v` menguji segmentasi, ekspor,
konversi FFmpeg dan aliran data dengan pengganti model. Workflow Actions
membangun library asli di Windows dan Linux, menguji pemuatan model, serta
menjalankan sampel suara sintetis Indonesia di Linux melalui CLI dan mikrofon virtual Chrome. Termux perlu diuji
terpisah pada perangkat Android. Lihat [asal kode dan model](THIRD_PARTY.md).
