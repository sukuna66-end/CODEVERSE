"""Generates the game's original sound effects and ambient music (no external assets)."""
import array
import math
import os
import wave

RATE = 22050
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")


def write(path, samples):
    peak = max(1e-9, max(abs(s) for s in samples))
    data = array.array("h", (int(max(-1, min(1, s / peak * 0.85)) * 32767) for s in samples))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def tone(freq, dur, decay=6.0, vol=1.0, shape="sine", f_end=None):
    n = int(RATE * dur)
    out, phase = [], 0.0
    for i in range(n):
        t = i / RATE
        f = freq if f_end is None else freq + (f_end - freq) * (i / n)
        phase += 2 * math.pi * f / RATE
        v = math.sin(phase)
        if shape == "soft_square":
            v = (v + math.sin(3 * phase) / 3 + math.sin(5 * phase) / 5) * 0.7
        attack = min(1.0, i / (RATE * 0.005))
        out.append(v * math.exp(-decay * t) * attack * vol)
    return out


def seq(notes, gap=0.0):
    out = []
    for freq, dur, decay in notes:
        out += tone(freq, dur, decay)
        out += [0.0] * int(RATE * gap)
    return out


def mix(*tracks):
    n = max(len(t) for t in tracks)
    return [sum(t[i] for t in tracks if i < len(t)) for i in range(n)]


def music():
    chords = [(220.00, 261.63, 329.63), (174.61, 220.00, 261.63), (261.63, 329.63, 392.00), (196.00, 246.94, 293.66)]
    seg = 4.0
    total = int(RATE * seg * len(chords))
    out = [0.0] * total
    for ci, chord in enumerate(chords):
        for i in range(int(RATE * seg)):
            t = i / RATE
            env = math.sin(math.pi * t / seg) ** 2
            vib = 1 + 0.003 * math.sin(2 * math.pi * 4.5 * t)
            v = sum(math.sin(2 * math.pi * f * vib * t) + 0.4 * math.sin(2 * math.pi * f * 2 * t) for f in chord)
            out[ci * int(RATE * seg) + i] += v * env * 0.12
        for k, f in enumerate((chord[2] * 2, chord[1] * 2, chord[0] * 4, chord[2] * 2)):
            start = ci * int(RATE * seg) + int(RATE * (0.5 + k * 0.9))
            for i, s in enumerate(tone(f, 0.8, 5.0, 0.35)):
                if start + i < total:
                    out[start + i] += s * 0.4
    return out


if __name__ == "__main__":
    sfx = os.path.join(ROOT, "sfx")
    os.makedirs(sfx, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "music"), exist_ok=True)
    write(os.path.join(sfx, "click.wav"), tone(1300, 0.05, 55))
    write(os.path.join(sfx, "success.wav"), seq([(523.25, 0.1, 6), (659.25, 0.1, 6), (783.99, 0.1, 6), (1046.5, 0.35, 4)]))
    write(os.path.join(sfx, "error.wav"), seq([(260, 0.14, 7), (196, 0.28, 5)]))
    write(os.path.join(sfx, "achievement.wav"), mix(
        seq([(783.99, 0.12, 5), (1046.5, 0.12, 5), (1318.5, 0.12, 5), (1568.0, 0.6, 3)]),
        seq([(392.0, 0.12, 5), (523.25, 0.12, 5), (659.25, 0.12, 5), (783.99, 0.6, 3)])))
    write(os.path.join(sfx, "unlock.wav"), mix(tone(400, 0.45, 2.5, 1.0, f_end=1400), [0.0] * int(RATE * 0.3) + tone(2093, 0.3, 8, 0.4)))
    write(os.path.join(ROOT, "music", "ambient.wav"), music())
    print("audio generated")
