#!/usr/bin/env python3
# Vcall-Bots — entry point.
# Userbot Telegram untuk streaming musik & video ke voice/video chat grup,
# lengkap dengan sistem antrian.
#
# Daftar perintah (ketik di dalam grup):
#   /play <judul/link>   — streaming musik (audio) ke voice chat
#   /vplay <judul/link>  — streaming video ke video chat
#   /skip                — lanjut ke item berikutnya di antrian
#   /stop                — hentikan dan keluar dari voice chat
#   /pause /resume       — jeda / lanjutkan
#   /queue               — lihat daftar antrian
#   /loop                — aktif/nonaktifkan pengulangan item saat ini
#   /shuffle             — acak urutan antrian
#   /volume <1-200>      — atur volume (%)
#   /now                 — tampilkan item yang sedang diputar + progress bar
#   /menu                — tampilkan daftar perintah
#   /ping                — cek status bot

import asyncio
import os

from pyrogram import Client, filters
from pyrogram.types import Message
from pytgcalls import PyTgCalls
from pytgcalls.exceptions import NoVideoSourceFound
from pytgcalls.types import StreamEnded

import config
from manager import Manager
from ytdlp import resolve, fmt_duration

if not config.SESSION_STRING:
    raise SystemExit(
        "❌ SESSION_STRING kosong. Jalankan dulu: python gen_session.py"
    )

# Loop event eksplisit dibuat SEBELUM Client. Pyrogram mengikat
# Client.loop = get_event_loop() saat konstruksi; jika nanti dijalankan
# lewat asyncio.run() (loop baru), akan muncul error "attached to a
# different loop". Loop ini dijadikan current lebih dulu, lalu main()
# dijalankan pada loop yang sama.
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

app = Client(
    "vcallbots",
    api_id=config.API_ID,
    api_hash=config.API_HASH,
    session_string=config.SESSION_STRING,
)
calls = PyTgCalls(app)
mgr = Manager(calls, app)

cmd = filters.command  # prefix default "/"


def _progress_bar(elapsed: float, total: int, length: int = 12) -> str:
    if not total or total <= 0:
        return "🔴 LIVE"
    ratio = max(0.0, min(1.0, elapsed / total))
    filled = round(ratio * length)
    bar = "▰" * filled + "▱" * (length - filled)
    return f"{bar}  {fmt_duration(int(elapsed))} / {fmt_duration(total)}"


async def _requester(m: Message) -> str:
    u = m.from_user
    return u.first_name if u else "seseorang"


def _build_queue_text(chat_id: int) -> str:
    p = mgr.players.get(chat_id)
    if not p or (not p.current and not p.queue):
        return "📭 Antrian kosong."
    lines = []
    if p.current:
        tag = "📹" if p.current_is_video else "🎵"
        lines.append(f"▶️ {tag} {p.current.title} [{fmt_duration(p.current.duration)}]")
    for i, (t, isv) in enumerate(p.queue[:10], 1):
        tag = "📹" if isv else "🎵"
        lines.append(f"{i}. {tag} {t.title} [{fmt_duration(t.duration)}]")
    extra = len(p.queue) - 10
    if extra > 0:
        lines.append(f"…dan {extra} lagi")
    return "📋 Antrian\n" + "\n".join(lines)


async def _build_now_text(chat_id: int) -> str | None:
    p = mgr.players.get(chat_id)
    if not p or not p.current:
        return None
    elapsed = await mgr.played_time(chat_id)
    tag = "📹" if p.current_is_video else "🎵"
    loop_tag = " 🔁" if p.loop else ""
    return (
        f"{tag} {p.current.title}{loop_tag}\n"
        f"{_progress_bar(elapsed, p.current.duration)}\n"
        f"🔊 {p.volume}% • 🙋 {p.current.requested_by}"
    )


@app.on_message(cmd(["play", "p"]) & filters.group)
async def play_cmd(_, m: Message):
    await _handle_play(m, is_video=False)


@app.on_message(cmd(["vplay", "v"]) & filters.group)
async def vplay_cmd(_, m: Message):
    await _handle_play(m, is_video=True)


async def _handle_play(m: Message, is_video: bool):
    query = " ".join(m.command[1:]).strip()
    if not query:
        await m.reply_text(
            f"❓ Sertakan judul/link.\nContoh: /{'vplay' if is_video else 'play'} "
            f"{'https://youtu.be/...' if is_video else 'judul lagu'}"
        )
        return
    status = await m.reply_text("🔎 Mencari...")
    try:
        track = await resolve(query, await _requester(m), is_video)
    except Exception as e:
        await status.edit_text(f"❌ Tidak ditemukan: {e}")
        return
    try:
        state = await mgr.play_or_queue(m.chat.id, track, is_video)
    except NoVideoSourceFound:
        await status.edit_text(
            "❌ Sumber video tidak dapat dibaca (kemungkinan link yang "
            "dikembalikan API sebenarnya audio-only, atau server sumber "
            "menolak permintaan). Coba judul/link lain, atau gunakan /play "
            "untuk audio saja."
        )
        return
    except Exception as e:
        await status.edit_text(
            f"❌ Gagal bergabung ke voice chat: {e}\n\n"
            "Pastikan: (1) voice/video chat pada grup sudah aktif, "
            "(2) akun userbot sudah menjadi anggota grup."
        )
        return
    kind = "📹 Video" if is_video else "🎵 Musik"
    dur = fmt_duration(track.duration)
    if state == "playing":
        await status.edit_text(f"▶️ {kind}: {track.title} [{dur}]\n🙋 {track.requested_by}")
    else:
        pos = state.split(":")[1]
        await status.edit_text(f"➕ Antrian #{pos}: {track.title} [{dur}]")


@app.on_message(cmd("skip") & filters.group)
async def skip_cmd(_, m: Message):
    try:
        nxt = await mgr.skip(m.chat.id)
    except Exception as e:
        await m.reply_text(f"❌ Gagal skip: {e}")
        return
    if nxt:
        await m.reply_text(f"⏭️ Sekarang: {nxt.title}")
    else:
        await m.reply_text("📭 Antrian habis, keluar dari voice chat.")


@app.on_message(cmd(["stop", "end"]) & filters.group)
async def stop_cmd(_, m: Message):
    await mgr.stop(m.chat.id)
    await m.reply_text("🛑 Dihentikan & keluar dari voice chat.")


@app.on_message(cmd("pause") & filters.group)
async def pause_cmd(_, m: Message):
    try:
        await mgr.pause(m.chat.id)
        await m.reply_text("⏸️ Dijeda.")
    except Exception:
        await m.reply_text("⚠️ Tidak ada yang sedang diputar.")


@app.on_message(cmd("resume") & filters.group)
async def resume_cmd(_, m: Message):
    try:
        await mgr.resume(m.chat.id)
        await m.reply_text("▶️ Dilanjutkan.")
    except Exception:
        await m.reply_text("⚠️ Tidak ada yang sedang dijeda.")


@app.on_message(cmd(["queue", "q"]) & filters.group)
async def queue_cmd(_, m: Message):
    await m.reply_text(_build_queue_text(m.chat.id))


@app.on_message(cmd("loop") & filters.group)
async def loop_cmd(_, m: Message):
    p = mgr.players.get(m.chat.id)
    if not p or not p.current:
        await m.reply_text("⚠️ Tidak ada yang sedang diputar.")
        return
    state = await mgr.toggle_loop(m.chat.id)
    await m.reply_text(f"🔁 Loop {'diaktifkan' if state else 'dinonaktifkan'}.")


@app.on_message(cmd("shuffle") & filters.group)
async def shuffle_cmd(_, m: Message):
    total = await mgr.shuffle(m.chat.id)
    if total == 0:
        await m.reply_text("📭 Antrian kosong, tidak ada yang diacak.")
        return
    await m.reply_text(f"🔀 Antrian diacak ({total} item).")


@app.on_message(cmd("volume") & filters.group)
async def volume_cmd(_, m: Message):
    p = mgr.players.get(m.chat.id)
    if not p or not p.current:
        await m.reply_text("⚠️ Tidak ada yang sedang diputar.")
        return
    args = m.command[1:]
    if not args or not args[0].isdigit():
        await m.reply_text(f"🔊 Volume saat ini: {p.volume}%\nContoh: /volume 80")
        return
    try:
        vol = await mgr.set_volume(m.chat.id, int(args[0]))
        await m.reply_text(f"🔊 Volume diatur ke {vol}%.")
    except Exception as e:
        await m.reply_text(f"❌ Gagal mengatur volume: {e}")


@app.on_message(cmd(["now", "np"]) & filters.group)
async def now_cmd(_, m: Message):
    text = await _build_now_text(m.chat.id)
    if text is None:
        await m.reply_text("📭 Tidak ada yang sedang diputar.")
        return
    await m.reply_text(text)


@app.on_message(cmd("menu") & filters.group)
async def menu_cmd(_, m: Message):
    u = m.from_user
    name = u.first_name if u else "kakak"
    uid = u.id if u else "-"
    caption = (
        f"🎬 VCALL-BOTS — MENU\n\n"
        f"Halo kak {name} 👋\n"
        f"User ID kamu: {uid}\n\n"
        "🎵 /play [judul/link] — Putar audio\n"
        "📹 /vplay [judul/link] — Putar video\n\n"
        "⏭ /skip — Item berikutnya\n"
        "🛑 /stop — Stop & keluar voice chat\n"
        "⏸ /pause — Jeda\n"
        "▶️ /resume — Lanjutkan\n\n"
        "📋 /queue — Lihat antrian\n"
        "🔁 /loop — Toggle ulang item\n"
        "🔀 /shuffle — Acak antrian\n\n"
        "🔊 /volume [1-200] — Atur volume\n"
        "🎧 /now — Now playing + progress bar\n\n"
        "🏓 /ping — Cek status bot"
    )
    menu_image = os.path.join(os.path.dirname(os.path.abspath(__file__)), "menu.jpg")
    if os.path.exists(menu_image):
        await m.reply_photo(menu_image, caption=caption)
    else:
        await m.reply_text(caption)


@app.on_message(cmd("ping") & filters.group)
async def ping_cmd(_, m: Message):
    await m.reply_text("🏓 Vcall-Bots aktif.")


@calls.on_update()
async def on_update(_, update):
    # StreamEnded (item selesai secara alami) -> lanjut ke antrian berikutnya.
    if isinstance(update, StreamEnded):
        nxt = await mgr.on_stream_ended(update.chat_id)
        if nxt:
            try:
                await app.send_message(update.chat_id, f"▶️ Sekarang: {nxt.title}")
            except Exception:
                pass


async def main():
    await app.start()
    await calls.start()
    me = await app.get_me()
    print(f"✅ Vcall-Bots online sebagai {me.first_name} (@{me.username or 'no-username'})")
    print("   Di dalam grup, ketik /menu untuk melihat daftar perintah.")
    await asyncio.Event().wait()  # jalan terus


if __name__ == "__main__":
    # Dijalankan pada loop yang SAMA dengan yang dipakai saat Client dibuat
    # (menghindari error "attached to a different loop"). Jangan pakai
    # asyncio.run() karena itu akan membuat loop baru.
    try:
        loop.run_until_complete(main())
    except KeyboardInterrupt:
        print("\n👋 Vcall-Bots berhenti.")
