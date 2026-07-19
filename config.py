# Vcall-Bots — template konfigurasi.
#
# Isi API_ID dan API_HASH di bawah sebelum menjalankan bot.
# Dapatkan keduanya di https://my.telegram.org

import os

# ── Kredensial Telegram (WAJIB) ──────────────────────────────────────────────
# Dapatkan di https://my.telegram.org
API_ID = 0          # contoh: 12345678
API_HASH = ""        # contoh: "abcdef1234567890abcdef1234567890"

# ── Session (JANGAN diisi manual) ────────────────────────────────────────────
# Otomatis terisi dari session.txt setelah menjalankan gen_session.py.
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_SESSION_FILE = os.path.join(_BASE_DIR, "session.txt")

SESSION_STRING = ""
if os.path.exists(_SESSION_FILE):
    with open(_SESSION_FILE, "r", encoding="utf-8") as _f:
        SESSION_STRING = _f.read().strip()

# ── Opsional ──────────────────────────────────────────────────────────────
OWNER_ID = 0          # user ID pemilik bot (disiapkan untuk fitur admin-only)
PREFIX = "/"
BOT_NAME = "Vcall-Bots"

# ── Validasi ──────────────────────────────────────────────────────────────
if not API_ID or not API_HASH:
    raise SystemExit(
        "❌ API_ID / API_HASH belum diisi di config.py.\n"
        "   Dapatkan kredensial di https://my.telegram.org lalu isi di file ini."
    )
