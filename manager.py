# Manajer streaming per-chat: antrian lagu + kontrol play/skip/stop/loop/volume via py-tgcalls.
# Satu voice-chat aktif per group. StreamEnded -> otomatis lanjut antrian (atau ulang kalau loop).
# Kalau voice chat belum aktif & akun userbot admin di group, otomatis dibuatkan.

import asyncio
import random
import time as _time

from pyrogram import Client
from pyrogram.errors import RPCError
from pyrogram.raw import functions
from pytgcalls import PyTgCalls
from pytgcalls.exceptions import NoActiveGroupCall, NoVideoSourceFound
from pytgcalls.types import MediaStream, AudioQuality, VideoQuality

from ytdlp import Track

# Jeda "guard" (detik) setelah skip manual: event StreamEnded yang nyusul dari
# stream LAMA (biasa muncul telat karena race condition pytgcalls) diabaikan
# supaya gak ke-pop dua track sekaligus dari antrian.
_SKIP_GUARD_SECONDS = 2.0


class ChatPlayer:
    """State streaming untuk satu group: antrian, lagu yang lagi diputar, loop, volume."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.queue: list[tuple[Track, bool]] = []  # (track, is_video)
        self.current: Track | None = None
        self.current_is_video = False
        self.loop = False
        self.volume = 100  # persen
        self.skip_guard_until = 0.0


class Manager:
    def __init__(self, calls: PyTgCalls, app: Client):
        self.calls = calls
        self.app = app
        self.players: dict[int, ChatPlayer] = {}
        self._lock = asyncio.Lock()

    def get(self, chat_id: int) -> ChatPlayer:
        p = self.players.get(chat_id)
        if p is None:
            p = ChatPlayer(chat_id)
            self.players[chat_id] = p
        return p

    def _stream(self, track: Track, is_video: bool) -> MediaStream:
        # Header disamain kayak yang dipakai buat resolve API (ytdlp.py), soalnya
        # beberapa CDN (savenow.to dkk) nolak/redirect request ffmpeg yang gak
        # bawa User-Agent -> ffmpeg baca halaman error, bukan videonya
        # (penyebab NoVideoSourceFound).
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            )
        }
        # reconnect_* -> kalau koneksi ke sumber sempat putus/lag di tengah jalan,
        # ffmpeg coba nyambung ulang alih-alih langsung nganggep stream abis
        # (penyebab video kayak berhenti sendiri padahal belum kelar).
        reconnect_flags = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"

        if is_video:
            return MediaStream(
                track.url,
                audio_flags=MediaStream.Flags.REQUIRED,
                video_flags=MediaStream.Flags.REQUIRED,
                video_parameters=VideoQuality.SD_360p,  # diturunin dari 480p biar gak berat/lag di VPS
                audio_parameters=AudioQuality.MEDIUM,
                headers=headers,
                ffmpeg_parameters=reconnect_flags,
            )
        return MediaStream(
            track.url,
            audio_flags=MediaStream.Flags.REQUIRED,
            video_flags=MediaStream.Flags.IGNORE,  # audio-only
            audio_parameters=AudioQuality.HIGH,
            headers=headers,
            ffmpeg_parameters=reconnect_flags,
        )

    async def _ensure_group_call(self, chat_id: int) -> None:
        """Coba buat voice chat otomatis kalau belum ada. Butuh akun userbot jadi admin
        di group dengan izin 'Manage Video Chats'. Kalau gagal (bukan admin dll),
        dibiarkan lewat -> error asli dari calls.play() yang akan muncul ke user."""
        try:
            peer = await self.app.resolve_peer(chat_id)
            await self.app.invoke(
                functions.phone.CreateGroupCall(
                    peer=peer,
                    random_id=random.randint(1, 2**31 - 1),
                )
            )
        except RPCError as e:
            if "GROUPCALL_ALREADY_STARTED" in str(e):
                return  # sudah ada voice chat aktif, aman
            # izin kurang / error lain -> biarkan, nanti calls.play() yang lempar error final

    async def _play_stream(
        self, chat_id: int, track: Track, is_video: bool, switching_type: bool
    ) -> None:
        """Play dengan auto-retry: kalau belum ada voice chat, coba buatkan dulu.
        Kalau tipe stream berubah (audio <-> video), leave_call dulu sebelum play
        ulang -- py-tgcalls kurang stabil kalau ganti flag audio/video tanpa
        keluar-masuk call, itu penyebab '/skip ke video keluar sendiri'."""
        if switching_type:
            try:
                await self.calls.leave_call(chat_id)
            except Exception:
                pass

        stream = self._stream(track, is_video)
        try:
            await self.calls.play(chat_id, stream)
        except NoActiveGroupCall:
            await self._ensure_group_call(chat_id)
            await self.calls.play(chat_id, stream)  # retry sekali; kalau gagal lagi, exception naik ke caller

    async def play_or_queue(self, chat_id: int, track: Track, is_video: bool) -> str:
        """Mulai muter kalau nganggur, atau masukin antrian. Balikin status buat pesan."""
        async with self._lock:
            p = self.get(chat_id)
            if p.current is None:
                p.current = track
                p.current_is_video = is_video
                await self._play_stream(chat_id, track, is_video, switching_type=False)
                return "playing"
            p.queue.append((track, is_video))
            return f"queued:{len(p.queue)}"

    async def _play_next(self, chat_id: int):
        async with self._lock:
            p = self.get(chat_id)

            # Loop: ulang lagu yang sama alih-alih lanjut ke antrian
            if p.loop and p.current is not None:
                await self._play_stream(chat_id, p.current, p.current_is_video, switching_type=False)
                return p.current

            if not p.queue:
                p.current = None
                try:
                    await self.calls.leave_call(chat_id)
                except Exception:
                    pass
                return None

            prev_is_video = p.current_is_video
            track, is_video = p.queue.pop(0)
            p.current = track
            p.current_is_video = is_video
            await self._play_stream(chat_id, track, is_video, switching_type=(prev_is_video != is_video))
            return track

    async def on_stream_ended(self, chat_id: int):
        """Dipanggil dari handler StreamEnded -> lanjut antrian (atau ulang kalau loop).
        Diabaikan kalau baru aja ada skip manual (guard window), biar event basi dari
        stream lama gak ke-proses dobel dan bikin antrian kelompat dua track."""
        p = self.get(chat_id)
        if _time.monotonic() < p.skip_guard_until:
            return None
        return await self._play_next(chat_id)

    async def skip(self, chat_id: int) -> Track | None:
        p = self.get(chat_id)
        async with self._lock:
            was_looping = p.loop
            p.loop = False  # /skip selalu maju ke lagu berikutnya, walau loop aktif
        try:
            result = await self._play_next(chat_id)
            return result
        finally:
            p.loop = was_looping
            p.skip_guard_until = _time.monotonic() + _SKIP_GUARD_SECONDS

    async def stop(self, chat_id: int):
        async with self._lock:
            p = self.get(chat_id)
            p.queue.clear()
            p.current = None
            p.loop = False
            p.skip_guard_until = _time.monotonic() + _SKIP_GUARD_SECONDS
        try:
            await self.calls.leave_call(chat_id)
        except Exception:
            pass

    async def pause(self, chat_id: int):
        await self.calls.pause(chat_id)

    async def resume(self, chat_id: int):
        await self.calls.resume(chat_id)

    async def toggle_loop(self, chat_id: int) -> bool:
        async with self._lock:
            p = self.get(chat_id)
            p.loop = not p.loop
            return p.loop

    async def shuffle(self, chat_id: int) -> int:
        async with self._lock:
            p = self.get(chat_id)
            random.shuffle(p.queue)
            return len(p.queue)

    async def set_volume(self, chat_id: int, volume: int) -> int:
        volume = max(1, min(200, volume))
        async with self._lock:
            p = self.get(chat_id)
            p.volume = volume
        await self.calls.change_volume_call(chat_id, volume)
        return volume

    async def played_time(self, chat_id: int) -> float:
        """Posisi playback saat ini (detik). Balikin 0 kalau gak didukung/gak ada yang main."""
        try:
            return await self.calls.time(chat_id)
        except Exception:
            return 0.0
