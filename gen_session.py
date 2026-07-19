# Vcall-Bots — generator session string.
# Jalankan sekali untuk login ke akun userbot. Session akan otomatis
# tersimpan ke session.txt, sehingga menjalankan main.py setelahnya
# tidak perlu mengulang proses OTP.
#
# Prasyarat: config.py sudah diisi API_ID/API_HASH.
#
# Cara pakai:
#     python gen_session.py

import os

from pyrogram import Client

import config

SESSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session.txt")


def main() -> None:
    if os.path.exists(SESSION_FILE):
        print(f"[i] {SESSION_FILE} sudah ada.")
        print("[i] Hapus file tersebut terlebih dahulu jika ingin login ulang.")
        return

    print("=" * 60)
    print(" Vcall-Bots — Generate Session")
    print("=" * 60)
    print("Login menggunakan nomor HP akun yang akan dijadikan userbot.")
    print("(Disarankan memakai akun terpisah, bukan akun pribadi utama.)\n")

    app = Client(
        name="gen_session",
        api_id=config.API_ID,
        api_hash=config.API_HASH,
        in_memory=True,
    )

    with app:
        session_string = app.export_session_string()

    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        f.write(session_string)

    print("\n" + "=" * 60)
    print(f"[OK] Login berhasil. Session tersimpan di: {SESSION_FILE}")
    print("     Sekarang jalankan: python main.py")
    print("=" * 60)


if __name__ == "__main__":
    main()
