import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
DUR = 4.0
N = int(SR * DUR)
rng = np.random.default_rng(12)


def t_axis():
    return np.arange(N) / SR


def env_exp(length, tau):
    t = np.arange(int(length * SR)) / SR
    return np.exp(-t / tau)


def lp(x, cutoff, order=2):
    sos = signal.butter(order, cutoff / (SR / 2), 'low', output='sos')
    return signal.sosfilt(sos, x)


def hp(x, cutoff, order=2):
    sos = signal.butter(order, cutoff / (SR / 2), 'high', output='sos')
    return signal.sosfilt(sos, x)


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo / (SR / 2), hi / (SR / 2)], 'band', output='sos')
    return signal.sosfilt(sos, x)


def add(buf, sig, at, gain=1.0, pan=0.0):
    i = int(at * SR)
    sig = sig[:max(0, N - i)]
    if len(sig) == 0:
        return
    l = gain * (1.0 - max(0.0, pan))
    r = gain * (1.0 + min(0.0, pan))
    buf[i:i + len(sig), 0] += sig * l
    buf[i:i + len(sig), 1] += sig * r


def noise(n):
    return rng.standard_normal(n)


def save(name, mix, peak=0.6):
    mix = mix / max(1e-9, np.max(np.abs(mix))) * peak
    wavfile.write(name, SR, (mix * 32767).astype(np.int16))
    print('wrote', name, 'peak', round(float(np.max(np.abs(mix))), 3))


# ---------------- clay stop-motion ----------------
mix = np.zeros((N, 2))
room = lp(noise(N), 300) * 0.035
mix[:, 0] += room
mix[:, 1] += lp(noise(N), 300) * 0.035

# 6 fps ticks
for i in range(24):
    at = i / 6.0
    n = int(0.008 * SR)
    click = hp(noise(n), 2500) * env_exp(0.008, 0.002) * 0.03
    add(mix, click, at, 1.0)

# reel whir + motor hum
whir = bp(noise(N), 260, 1400) * (0.55 + 0.45 * np.sin(2 * np.pi * 4.0 * t_axis())) * 0.05
hum = np.sin(2 * np.pi * 72 * t_axis()) * 0.02
mix[:, 0] += whir + hum
mix[:, 1] += np.roll(whir, 120) + hum

# warm pad under the whole clip
pad = (np.sin(2 * np.pi * 110 * t_axis()) + 0.6 * np.sin(2 * np.pi * 165 * t_axis())) * 0.022
pad *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t_axis())
mix[:, 0] += pad
mix[:, 1] += np.roll(pad, 200)

# steady marimba pulse
for i in range(8):
    at = i * 0.5 + 0.05
    f = (220.0, 261.63, 329.63, 261.63, 293.66, 329.63, 392.0, 329.63)[i]
    n = int(0.4 * SR)
    tt = np.arange(n) / SR
    tone = np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.12) * 0.05
    add(mix, tone, at, 1.0, pan=0.15 if i % 2 else -0.15)

# soft marimba motif
notes = [(0.18, 220.0), (0.68, 277.18), (1.18, 329.63), (1.68, 440.0), (2.68, 329.63), (3.18, 277.18)]
for at, f in notes:
    n = int(0.9 * SR)
    tt = np.arange(n) / SR
    tone = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2 * tt) + 0.12 * np.sin(2 * np.pi * f * 3 * tt))
    tone *= np.exp(-tt / 0.28) * 0.11
    add(mix, tone, at, 1.0, pan=-0.25 if at < 2 else 0.25)

# clapper snap at 2.17
n = int(0.05 * SR)
snap = hp(noise(n), 1400) * env_exp(0.05, 0.012)
add(mix, snap, 2.17, 0.32)
n = int(0.25 * SR)
body = np.sin(2 * np.pi * 165 * np.arange(n) / SR) * env_exp(0.25, 0.05) * 0.3
add(mix, body, 2.17, 1.0)
n = int(0.03 * SR)
snap2 = hp(noise(n), 1800) * env_exp(0.03, 0.006)
add(mix, snap2, 2.28, 0.18)

# clay squishes
for at, f in ((0.42, 140), (1.42, 120), (2.95, 150)):
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    squish = lp(noise(n), 350) * np.exp(-tt / 0.035) * 0.12
    squish += np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.05) * 0.08
    add(mix, squish, at, 1.0, pan=0.2)

# final thunk
n = int(0.6 * SR)
tt = np.arange(n) / SR
thunk = np.sin(2 * np.pi * 82 * tt) * np.exp(-tt / 0.14) * 0.28
thunk += lp(noise(n), 500) * np.exp(-tt / 0.05) * 0.16
add(mix, thunk, 3.52, 1.0)

# fade edges
fade = np.ones(N)
fade[:int(0.03 * SR)] = np.linspace(0, 1, int(0.03 * SR))
fade[-int(0.12 * SR):] = np.linspace(1, 0, int(0.12 * SR))
mix *= fade[:, None]
save('A:/blender-projects/anim-reel/clay.wav', mix)

# ---------------- low-poly fly-through ----------------
mix = np.zeros((N, 2))
t = t_axis()

# rising drone
f0 = 55 * (1.0 + 0.9 * (t / DUR) ** 1.4)
phase = 2 * np.pi * np.cumsum(f0) / SR
drone = signal.sawtooth(phase) * 0.05 + signal.sawtooth(phase * 1.5 + 0.6) * 0.03
cut = 180 + 1500 * (t / DUR) ** 2
drone_l = np.zeros(N)
drone_r = np.zeros(N)
block = 2048
for i in range(0, N, block):
    j = min(N, i + block)
    fc = cut[min(i, N - 1)]
    sos = signal.butter(2, min(0.99, fc / (SR / 2)), 'low', output='sos')
    drone_l[i:j] = signal.sosfilt(sos, drone[i:j])
    drone_r[i:j] = np.roll(drone_l, 60)[i:j]
mix[:, 0] += drone_l * (0.4 + 0.6 * t / DUR)
mix[:, 1] += drone_r * (0.4 + 0.6 * t / DUR)

# sub pulse
sub = np.sin(2 * np.pi * (42 + 12 * t / DUR) * t) * 0.09
mix[:, 0] += sub
mix[:, 1] += sub

# kicks
for i in range(6):
    at = 0.5 + i * 0.55
    n = int(0.3 * SR)
    tt = np.arange(n) / SR
    f = 115 * np.exp(-tt / 0.035) + 42
    kick = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.1) * 0.26
    add(mix, kick, at, 1.0)

# whooshes
for at, pan in ((0.15, -0.6), (0.95, 0.6), (1.75, -0.5), (2.55, 0.5)):
    n = int(0.8 * SR)
    tt = np.arange(n) / SR
    nz = noise(n)
    center = 500 + 2600 * (tt / 0.8) ** 1.5
    out = np.zeros(n)
    blk = 1024
    for i in range(0, n, blk):
        j = min(n, i + blk)
        fc = center[min(i, n - 1)]
        sos = signal.butter(2, [max(80, fc * 0.4) / (SR / 2), min(0.95, fc * 2 / (SR / 2))], 'band', output='sos')
        out[i:j] = signal.sosfilt(sos, nz[i:j])
    win = np.sin(np.pi * tt / 0.8) ** 2
    add(mix, out * win, at, 0.34, pan=pan)

# riser into impact
n = int(1.1 * SR)
tt = np.arange(n) / SR
nz = noise(n)
out = np.zeros(n)
blk = 1024
for i in range(0, n, blk):
    j = min(n, i + blk)
    fc = 400 + 5000 * (i / n) ** 2
    sos = signal.butter(2, min(0.95, fc / (SR / 2)), 'high', output='sos')
    out[i:j] = signal.sosfilt(sos, nz[i:j])
riser = out * (tt / 1.1) ** 2.2 * 0.2
add(mix, riser, 2.6, 1.0)
sw = np.sin(2 * np.pi * np.cumsum(180 + 900 * (tt / 1.1) ** 2) / SR) * (tt / 1.1) ** 2 * 0.05
add(mix, sw, 2.6, 1.0)

# reverse cymbal 3.3-3.7
n = int(0.4 * SR)
tt = np.arange(n) / SR
rev = hp(noise(n), 2400) * (tt / 0.4) ** 3 * 0.22
add(mix, rev, 3.3, 1.0)

# impact at 3.68
n = int(0.32 * SR)
tt = np.arange(n) / SR
subh = np.sin(2 * np.pi * 38 * tt) * np.exp(-tt / 0.12) * 0.4
add(mix, subh, 3.68, 1.0)
n = int(0.5 * SR)
tt = np.arange(n) / SR
crash = lp(noise(n), 7000) * np.exp(-tt / 0.11) * 0.26
add(mix, crash, 3.68, 1.0)
n = int(0.25 * SR)
tt = np.arange(n) / SR
metal = (np.sin(2 * np.pi * 880 * tt) * 0.3 + np.sin(2 * np.pi * 1320 * tt) * 0.2) * np.exp(-tt / 0.08) * 0.12
add(mix, metal, 3.68, 1.0)

fade = np.ones(N)
fade[:int(0.02 * SR)] = np.linspace(0, 1, int(0.02 * SR))
fade[-int(0.05 * SR):] = np.linspace(1, 0, int(0.05 * SR))
mix *= fade[:, None]
save('A:/blender-projects/anim-reel/fly.wav', mix)
