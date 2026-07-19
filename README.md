# Vcall-Bots

Userbot Telegram untuk memutar audio dan video secara langsung di voice chat
maupun video chat grup, lengkap dengan sistem antrian, kontrol pemutaran,
dan pengaturan volume.

## Daftar Isi

- [Fitur](#fitur)
- [Cara Kerja](#cara-kerja)
- [Prasyarat](#prasyarat)
- [Instalasi](#instalasi)
- [Konfigurasi](#konfigurasi)
- [Menjalankan Bot](#menjalankan-bot)
- [Daftar Perintah](#daftar-perintah)
- [Struktur Proyek](#struktur-proyek)
- [Menjalankan di Latar Belakang (VPS)](#menjalankan-di-latar-belakang-vps)
- [Keterbatasan yang Diketahui](#keterbatasan-yang-diketahui)
- [Kontribusi](#kontribusi)
- [Lisensi](#lisensi)
- [Sangkalan](#sangkalan)

## Fitur

- Streaming audio (`/play`) dan video (`/vplay`) langsung ke voice/video chat
  grup Telegram, tanpa proses unduh manual.
- Sistem antrian per grup — setiap grup memiliki antrian dan status
  pemutaran masing-masing secara independen.
- Kontrol pemutaran lengkap: `/skip`, `/stop`, `/pause`, `/resume`.
- `/loop` untuk mengulang item yang sedang diputar, `/shuffle` untuk
  mengacak antrian.
- `/volume` untuk mengatur volume pemutaran (1–200%).
- `/now` menampilkan item yang sedang diputar beserta progress bar.
- `/menu` menampilkan daftar perintah lengkap dengan gambar banner.
- Login sekali via session string — tidak perlu memasukkan ulang nomor
  telepon/OTP setiap menjalankan bot.
- Auto-reconnect pada sumber media untuk menjaga stabilitas pemutaran.

## Cara Kerja

Vcall-Bots berjalan sebagai **userbot** (menggunakan akun Telegram biasa,
bukan bot resmi dari BotFather). Hal ini diperlukan karena hanya akun
pengguna (user account) yang dapat bergabung ke voice chat dan video chat
grup melalui API Telegram — akun bot resmi tidak memiliki kemampuan ini.

Konsekuensinya, seluruh pesan yang dikirim bot (termasuk `/menu`) berupa
teks biasa tanpa inline button, karena Telegram hanya merender inline
keyboard pada pesan yang dikirim oleh akun bot resmi, bukan userbot.

Pemutaran media memanfaatkan [Pyrofork](https://github.com/Mayuri-Chan/pyrofork)
(fork Pyrogram yang aktif dikembangkan) untuk komunikasi MTProto, dan
[py-tgcalls](https://github.com/pytgcalls/pytgcalls) untuk streaming
audio/video ke voice chat melalui WebRTC.

## Prasyarat

- Python 3.10 atau lebih baru
- `ffmpeg` terpasang di sistem
- Akun Telegram yang akan dijadikan userbot (disarankan akun terpisah,
  bukan akun pribadi utama)
- `API_ID` dan `API_HASH` dari [my.telegram.org](https://my.telegram.org)

Memasang `ffmpeg` (Debian/Ubuntu):

```bash
sudo apt update && sudo apt install -y ffmpeg
```

## Instalasi

```bash
git clone https://github.com/Yamzzdev/VcallBots-Telegram
cd Vcall-Bots
```

Buat dan aktifkan virtual environment (wajib pada Debian/Ubuntu versi baru
yang menerapkan [PEP 668](https://peps.python.org/pep-0668/)):

```bash
python3 -m venv venv
source venv/bin/activate
```

Pasang dependensi:

```bash
pip install -r requirements.txt
```

## Konfigurasi

Buka `config.py`, lalu isi `API_ID` dan `API_HASH`:

```python
API_ID = 12345678
API_HASH = "abcdef1234567890abcdef1234567890"
```

> Karena `config.py` ikut ter-commit ke repository, pastikan tidak mem-push
> perubahan berisi kredensial asli ke repository publik. Jika repository
> kamu publik, pertimbangkan menjalankan
> `git update-index --skip-worktree config.py` setelah mengisi kredensial,
> agar perubahan lokal pada file ini tidak ikut ter-tracking oleh Git.

Generate session string untuk akun userbot (dijalankan satu kali):

```bash
python gen_session.py
```

Ikuti instruksi (nomor telepon, kode OTP, dan password 2FA jika ada).
Setelah berhasil, session otomatis tersimpan ke `session.txt` sehingga
tidak perlu login ulang pada penggunaan berikutnya.

## Menjalankan Bot

```bash
python main.py
```

Bot akan mencetak status berhasil online beserta nama akun userbot yang
digunakan. Selanjutnya, undang akun userbot tersebut ke grup Telegram yang
diinginkan.

Untuk fitur auto-create voice chat (bot membuka voice chat secara otomatis
apabila belum aktif), jadikan akun userbot sebagai admin grup dengan izin
**Manage Video Chats**. Tanpa izin tersebut, voice/video chat perlu dibuka
secara manual terlebih dahulu sebelum menggunakan `/play` atau `/vplay`.

## Daftar Perintah

| Perintah | Keterangan |
|---|---|
| `/play <judul/link>` | Memutar audio di voice chat |
| `/vplay <judul/link>` | Memutar video di video chat |
| `/skip` | Melompat ke item berikutnya di antrian |
| `/stop` | Menghentikan pemutaran dan keluar dari voice chat |
| `/pause` | Menjeda pemutaran |
| `/resume` | Melanjutkan pemutaran yang dijeda |
| `/queue` | Menampilkan daftar antrian |
| `/loop` | Mengaktifkan/menonaktifkan pengulangan item saat ini |
| `/shuffle` | Mengacak urutan antrian |
| `/volume <1-200>` | Mengatur volume pemutaran (%) |
| `/now` | Menampilkan item yang sedang diputar beserta progress bar |
| `/menu` | Menampilkan daftar perintah |
| `/ping` | Memeriksa status bot |

## Struktur Proyek

```
Vcall-Bots/
├── main.py            # Entry point, definisi seluruh perintah
├── manager.py         # Manajemen antrian & kontrol streaming per grup
├── ytdlp.py            # Resolver judul/link menjadi metadata + URL media
├── gen_session.py     # Generator session string (login satu kali)
├── config.py            # Konfigurasi -- isi API_ID/API_HASH di sini
├── requirements.txt    # Daftar dependensi Python
├── menu.jpg             # Gambar banner untuk /menu
└── LICENSE
```

## Menjalankan di Latar Belakang (VPS)

Menggunakan `screen`:

```bash
screen -S vcallbots
source venv/bin/activate
python main.py
# tekan Ctrl+A lalu D untuk keluar tanpa menghentikan proses
```

Kembali ke sesi: `screen -r vcallbots`

Menggunakan `systemd` (opsional, lebih andal untuk restart otomatis):
buat berkas unit di `/etc/systemd/system/vcallbots.service` yang mengarah
ke `venv/bin/python main.py` dengan `WorkingDirectory` ke folder proyek ini,
lalu aktifkan dengan `systemctl enable --now vcallbots`.

## Keterbatasan yang Diketahui

- Tidak ada inline button, sesuai penjelasan pada bagian
  [Cara Kerja](#cara-kerja).
- Kualitas dan kestabilan pemutaran video bergantung pada spesifikasi
  server (encoding video dilakukan secara real-time) serta kestabilan
  sumber media dari API pihak ketiga yang digunakan.
- Auto-create voice chat memerlukan akun userbot memiliki hak admin dengan
  izin **Manage Video Chats** di grup terkait.
- Proyek ini bergantung pada API resolusi media pihak ketiga yang berada
  di luar kendali proyek ini; ketersediaannya tidak dijamin.

## Kontribusi

Kontribusi dalam bentuk _pull request_ maupun laporan _issue_ sangat
diterima. Sebelum mengirimkan perubahan besar, disarankan membuka _issue_
terlebih dahulu untuk mendiskusikan perubahan yang diusulkan.

## Lisensi

Proyek ini dirilis di bawah [Lisensi MIT](LICENSE).

## Sangkalan

Proyek ini dibuat untuk tujuan pembelajaran dan penggunaan pribadi.
Penggunaan userbot tunduk pada
[Ketentuan Layanan Telegram](https://telegram.org/tos). Pengguna
bertanggung jawab penuh atas cara proyek ini digunakan, termasuk
memastikan konten yang diputar tidak melanggar hak cipta pihak lain atau
ketentuan platform yang berlaku.
