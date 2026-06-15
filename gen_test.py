#!/usr/bin/env python3
"""生成一段干净的吉他单音 riff(Karplus-Strong 拨弦合成),用于验证转写链路。
   不依赖任何录音 —— 我们知道每个音的真值,可以直接核对转写准不准。"""
import numpy as np
from scipy.io import wavfile

SR = 22050

def pluck(freq, dur, sr=SR, decay=0.996):
    """Karplus-Strong:听起来像拨弦的单音。"""
    n = int(sr * dur)
    N = max(2, int(sr / freq))
    buf = np.random.uniform(-1, 1, N)
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % N]
        buf[i % N] = decay * 0.5 * (buf[i % N] + buf[(i + 1) % N])
    # 加一点淡入淡出
    env = np.ones(n)
    a = int(0.005 * sr)
    env[:a] = np.linspace(0, 1, a)
    env[-a:] = np.linspace(1, 0, a)
    return out * env

def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)

# 一段简单 riff(MIDI 音高, 时长秒)。E 小调五声感:E3 G3 A3 B3 D4 ...
# E3=52 G3=55 A3=57 B3=59 D4=62 E4=64
riff = [(52,0.4),(55,0.4),(57,0.4),(59,0.4),(62,0.4),(64,0.6),
        (62,0.4),(59,0.4),(57,0.4),(55,0.4),(52,0.8)]

sig = []
for m, d in riff:
    sig.append(pluck(midi_hz(m), d))
    sig.append(np.zeros(int(SR * 0.05)))  # 音间小间隔
audio = np.concatenate(sig)
audio = audio / np.max(np.abs(audio)) * 0.9
wavfile.write("test_guitar_riff.wav", SR, (audio * 32767).astype(np.int16))

# 同时打印真值,方便核对
names = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
print("真值 riff:")
for m, d in riff:
    print(f"  {names[m%12]}{m//12-1}  ({d}s)")
print(f"\n已生成 test_guitar_riff.wav  时长 {len(audio)/SR:.2f}s")
