"""Generar estímulos PCM16 estéreo; solo biblioteca estándar."""
import math
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def frequency(t):
    if 1 <= t < 3:
        return 440.
    if 3 <= t < 5:
        return 440 * 2**(-24/1200)
    if 5 <= t < 7:
        return 440 * 2**(24/1200)
    if 7 <= t < 9:
        return 440 * 2**(35 * math.sin(4*math.pi*(t-7))/1200)
    if 9 <= t < 11:
        return 220 * 2**((t-9)/2)
    return 0.

def generate(rate):
    phase = 0.
    samples = bytearray()
    for index in range(12 * rate):
        t = index / rate
        hz = frequency(t)
        value = round(8192*math.sin(phase)) if hz else 0
        # Distinct channel gains make swaps visible in a paired stereo null.
        samples.extend(struct.pack("<hh", value, round(value/2)))
        phase = (phase + math.tau*hz/rate) % math.tau
    with wave.open(str(ROOT / f"PITCH-{rate}.wav"), "wb") as wav:
        wav.setparams((2, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(samples)

if __name__ == "__main__":
    for rate in (44100, 48000):
        generate(rate)
