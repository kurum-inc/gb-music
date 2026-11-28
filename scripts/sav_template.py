"""
FX Hammer .sav Sound Effect Generator Template for GB Studio 4.x
Usage: Define effects as frame lists, then call generate_sav().
"""


def generate_sav(filename, effects):
    """
    Generate an FX Hammer .sav file (32,768 bytes).

    Args:
        filename: Output file path
        effects: List of effect dicts:
            {
                'flag': 0x30 (Ch2 pulse only), 0x03 (Ch4 noise only), or 0x33 (both),
                'frames': [(duration, ch2_pan, ch2_vol, ch2_duty, ch2_freq,
                            ch4_pan, ch4_vol, ch4_freq), ...]
            }
            Max 60 effects, max 32 frames per effect.
            Duration 0 = end marker (added automatically).
            Use PAN_CH2 for ch2_pan and PAN_CH4 for ch4_pan (they are NOT the same value),
            and note(k) for ch2_freq.
    """
    check_effects(effects)
    buf = bytearray(b'\x00' * 32768)

    # Magic header
    buf[0x009:0x012] = b'FX HAMMER'

    # Channel flags
    for i, ef in enumerate(effects[:60]):
        buf[0x300 + i] = ef['flag']

    # Effect data
    for i, ef in enumerate(effects[:60]):
        base = 0x400 + i * 0x100
        for fi, frame in enumerate(ef['frames'][:32]):
            off = base + fi * 8
            for bi, b in enumerate(frame):
                buf[off + bi] = b & 0xFF
        # Terminator (duration=0) already zeroed

    with open(filename, 'wb') as f:
        f.write(buf)
    print(f"Wrote {filename} ({len(effects)} effects)")


def check_effects(effects):
    """Reject bytes that GB Studio would play wrong (silent noise, broken pitch)."""
    for i, ef in enumerate(effects):
        for fi, fr in enumerate(ef['frames']):
            dur, p2, v2, duty, freq, p4, v4, nfreq = fr
            assert 1 <= dur <= 255, f"effect {i} frame {fi}: duration {dur}"
            assert p2 & ~PAN_CH2 & 0xFF == 0, f"effect {i} frame {fi}: ch2 pan {p2:#04x} (use PAN_CH2 = 0x22)"
            assert p4 & ~PAN_CH4 & 0xFF == 0, f"effect {i} frame {fi}: ch4 pan {p4:#04x} (use PAN_CH4 = 0x88)"
            if p2:
                assert NOTE_MIN <= freq <= NOTE_MAX and freq % 2 == 0, \
                    f"effect {i} frame {fi}: ch2 note {freq:#04x} (use note(k), k = 0..71)"


# === Constants ===
# Panning (NR51 bits). GB Studio writes NR51 = 0xFF with the bits of the channels used in the
# frame replaced by their pan byte, so each channel must use ITS OWN bits:
#   Ch2: 0x20 = left, 0x02 = right, 0x22 = both
#   Ch4: 0x80 = left, 0x08 = right, 0x88 = both
# Writing 0x22 as the ch4 pan gives NR51 = 0x77: the noise channel runs but is cut from both
# speakers, so the noise part of the effect is silent.
PAN_CH2 = 0x22    # Ch2 (pulse) on both L+R speakers
PAN_CH4 = 0x88    # Ch4 (noise) on both L+R speakers
PAN_BOTH = PAN_CH2  # Deprecated alias (ch2 only). Do not use for ch4_pan.
PAN_NONE = 0x00   # Channel not used in this frame (its registers are not written)

# Volume byte = NRx2 register, written as is:
#   upper nibble = volume (0-F), bit3 = envelope direction (1 = up), lower 3 bits = envelope pace.
# Pace 0 (all values below) = envelope OFF: the volume stays constant for the whole frame.
# For a fade, lower the volume step by step in the following frames.
VOL_MAX = 0xF8          # Vol 15, constant
VOL_LOUD = 0xB8         # Vol 11, constant
VOL_MED = 0x78          # Vol 7, constant
VOL_QUIET = 0x48        # Vol 4, constant
VOL_SILENT = 0x08       # Vol 0 (silent, channel stays on)
VOL_LOUD_DECAY, VOL_MED_DECAY = VOL_LOUD, VOL_MED  # Deprecated names (they never decayed)
# Noise is much louder than a pulse at the same volume. Keep ch4 volume <= 0x88 unless the
# effect really is a big explosion, or it will be louder than the BGM.

# Duty cycle register
DUTY_12 = 0x00   # 12.5% - thin, buzzy
DUTY_25 = 0x40   # 25% - hollow
DUTY_50 = 0x80   # 50% - full square wave (most common)
DUTY_75 = 0xC0   # 75% - same as 25% but inverted

# Ch2 frequency byte = a NOTE, not a register value: 0x40 + 2*k, k = semitones above C2 (0..71).
# GB Studio looks it up in its note table. 0x40 = C2, 0x58 = C3, 0x70 = C4, 0x88 = C5,
# 0xA0 = C6, 0xB8 = C7, 0xCE = B7 (highest). 0xD0 and above run past the table and break
# (0xD0 plays frequency 0, the lowest possible pitch).
NOTE_MIN, NOTE_MAX = 0x40, 0xCE


def note(k):
    """ch2_freq byte for k semitones above C2 (0..71)."""
    assert 0 <= k <= 71, f"note {k} out of range 0..71"
    return 0x40 + 2 * k

# Noise frequency: lower value = higher pitch noise
# 0x20 = crash/white noise | 0x30-0x40 = medium | 0x50-0x70 = soft/filtered


# === Common SFX Patterns ===

def sfx_hit(vol=VOL_MAX):
    """Sharp impact sound."""
    return {
        'flag': 0x33,
        'frames': [
            (1, PAN_CH2, vol, DUTY_50, 0xB0, PAN_CH4, 0x88, 0x20),
            (1, PAN_CH2, 0xC8, DUTY_25, 0xA0, PAN_CH4, 0x78, 0x30),
            (1, PAN_CH2, 0x98, DUTY_50, 0x90, PAN_CH4, 0x58, 0x40),
            (1, PAN_CH2, 0x58, DUTY_25, 0x80, PAN_CH4, 0x38, 0x50),
        ]
    }

def sfx_jump():
    """Ascending pitch sweep."""
    return {
        'flag': 0x30,
        'frames': [(1, PAN_CH2, 0xF8, DUTY_25, note(32 + i * 6), 0, 0, 0)
                   for i in range(6)]   # 0x80 .. 0xBC
    }

def sfx_coin():
    """Quick two-tone collect sound."""
    return {
        'flag': 0x33,
        'frames': [
            (2, PAN_CH2, VOL_MAX, DUTY_50, 0xB8, PAN_CH4, 0x38, 0x60),
            (2, PAN_CH2, VOL_MAX, DUTY_50, 0xC8, 0, 0, 0),
            (3, PAN_CH2, 0xC8, DUTY_50, 0xC8, 0, 0, 0),
            (2, PAN_CH2, 0x88, DUTY_50, 0xC8, 0, 0, 0),
        ]
    }

def sfx_explosion(length=8):
    """Loud noise burst with decay."""
    frames = []
    for i in range(length):
        vol = max(0x18, 0xF8 - i * 0x20)
        frames.append((2, PAN_CH2, vol, DUTY_50, 0x60, PAN_CH4, vol, 0x20 + i * 3))
    return {'flag': 0x33, 'frames': frames}

def sfx_confirm():
    """UI confirmation beep."""
    return {
        'flag': 0x30,
        'frames': [
            (2, PAN_CH2, VOL_MAX, DUTY_50, 0xA0, 0, 0, 0),
            (4, PAN_CH2, 0xD8, DUTY_50, 0xB0, 0, 0, 0),
        ]
    }

def sfx_cursor():
    """Subtle cursor movement tick."""
    return {
        'flag': 0x30,
        'frames': [
            (1, PAN_CH2, 0xA8, DUTY_25, 0xA0, 0, 0, 0),
            (1, PAN_CH2, 0x68, DUTY_25, 0xA8, 0, 0, 0),
        ]
    }

def sfx_pinpon():
    """Correct answer chime (ピンポーン)."""
    return {
        'flag': 0x30,
        'frames': [
            (8, PAN_CH2, VOL_MAX, DUTY_50, 0xB0, 0, 0, 0),   # ピン
            (12, PAN_CH2, 0xD8, DUTY_50, 0xC0, 0, 0, 0),     # ポーン
            (6, PAN_CH2, 0xA8, DUTY_50, 0xC0, 0, 0, 0),      # fade
            (4, PAN_CH2, 0x68, DUTY_50, 0xC0, 0, 0, 0),      # tail
        ]
    }


# === Example usage ===
if __name__ == '__main__':
    effects = [
        sfx_hit(),
        sfx_jump(),
        sfx_coin(),
        sfx_explosion(),
        sfx_confirm(),
        sfx_cursor(),
        sfx_pinpon(),
    ]
    generate_sav('/tmp/example_sfx.sav', effects)
