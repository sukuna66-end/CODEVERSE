"""Audio manager. Never raises: a missing audio backend must not break the game."""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX = ("click", "success", "error", "achievement", "unlock")


class AudioManager:
    def __init__(self, music_volume=0.5, sfx_volume=0.8, muted=False):
        self.music_volume, self.sfx_volume, self.muted = music_volume, sfx_volume, muted
        self._sounds, self._music = {}, None

    def _load(self, path):
        try:
            from kivy.core.audio import SoundLoader
            return SoundLoader.load(path)
        except Exception:
            return None

    def play(self, name):
        if self.muted or self.sfx_volume <= 0 or name not in SFX:
            return
        if name not in self._sounds:
            self._sounds[name] = self._load(os.path.join(BASE, "assets", "sfx", name + ".wav"))
        snd = self._sounds[name]
        if snd:
            try:
                snd.volume = self.sfx_volume
                snd.stop()
                snd.play()
            except Exception:
                pass

    def start_music(self):
        if self._music is None:
            self._music = self._load(os.path.join(BASE, "assets", "music", "ambient.wav"))
            if self._music:
                self._music.loop = True
        self.apply()

    def apply(self):
        snd = self._music
        if not snd:
            return
        try:
            snd.volume = 0.0 if self.muted else self.music_volume
            if snd.volume > 0 and snd.state != "play":
                snd.play()
            elif snd.volume == 0 and snd.state == "play":
                snd.stop()
        except Exception:
            pass

    def pause(self):
        """Android: stop music while the app is in the background."""
        try:
            if self._music and self._music.state == "play":
                self._music.stop()
        except Exception:
            pass
