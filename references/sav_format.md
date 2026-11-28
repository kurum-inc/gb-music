# FX Hammer .sav Format Reference

Full specification of the FX Hammer sound effect format as used by GB Studio 4.x.

## File Structure

Total size: 32,768 bytes (8KB SRAM dump)

```
Offset  Size    Content
------  ------  -------
0x000   9       Padding (zeros)
0x009   9       Magic: "FX HAMMER"
0x012   ...     Padding
0x300   60      Channel flags (1 byte per effect slot)
0x400   15360   Effect data (60 slots × 256 bytes each)
```

## Channel Flags (offset 0x300)

One byte per effect slot (0-59):
- `0x00` = Empty/unused slot
- `0x30` = Ch2 (pulse) only
- `0x03` = Ch4 (noise) only
- `0x33` = Both Ch2 and Ch4

The high nibble controls Ch2, low nibble controls Ch4.

FX Hammer only uses channels 2 and 4, leaving channels 1 and 3 free for background music.

## Effect Data (offset 0x400 + index × 0x100)

Each effect slot is 256 bytes, containing up to 32 frames of 8 bytes each.

### Frame Format (8 bytes)

```
Byte  Purpose            GB Register
----  -------            -----------
0     Duration           (frames to hold, 0 = end marker)
1     Ch2 Panning        NR51 bits for Ch2 (0x22)
2     Ch2 Volume/Env     NR22 (volume + envelope)
3     Ch2 Duty Cycle     NR21 (wave duty pattern)
4     Ch2 Note           note index 0x40 + 2k (GB Studio looks up NR23/NR24)
5     Ch4 Panning        NR51 bits for Ch4 (0x88)
6     Ch4 Volume/Env     NR42 (volume + envelope)
7     Ch4 Frequency      NR43 (polynomial counter)
```

### Duration
- 1 = 1/64 second (GB Studio steps sound effects from a 256 Hz timer; 1 unit = 4 ticks)
- Higher values = longer hold (255 max)
- 0 = end of effect (terminator)
- Every frame re-triggers the channels it uses (NR24 / NR44), so the envelope restarts each frame

### Panning

Each channel has its own bits in NR51. **The ch2 and ch4 pan bytes are different values:**

| | Both | Left | Right | Not used |
|---|---|---|---|---|
| Ch2 pan (byte 1) | `0x22` | `0x20` | `0x02` | `0x00` |
| Ch4 pan (byte 5) | `0x88` | `0x80` | `0x08` | `0x00` |

GB Studio's compiler sets NR51 to `0xFF` with the bits of the channels used in the frame
replaced by their pan bytes (so a frame using both channels gets `0x55 | ch2_pan | ch4_pan`).
**Writing `0x22` as the ch4 pan gives NR51 = `0x77`: the noise channel runs but is cut from both
speakers, so the noise part is silent.** A pan of `0x00` means the channel is not written in
that frame (whatever it was playing keeps ringing).

### Volume/Envelope Register (NR22/NR42)

The byte is written to the register as is.
```
Bits 7-4: Initial volume (0-15, F=loudest)
Bit  3:   Envelope direction (0=decrease, 1=increase)
Bits 2-0: Envelope pace (0=envelope off, 1-7=step every n/64 s, 1=fastest)
```

Common values (all with pace 0, so the volume stays **constant** for the frame):
- `0xF8` = Vol 15
- `0xB8` = Vol 11
- `0x78` = Vol 7
- `0x48` = Vol 4 (quiet)
- `0x08` = Vol 0 (silent, channel stays on)

To fade out, lower the volume over the following frames (`0xF8`, `0xB8`, `0x78`, ...), or use
a decreasing envelope such as `0xF1` / `0xF2` (vol 15, down one step every 1/64 or 2/64 s).
Values with the upper 5 bits all 0 (`0x00`-`0x07`) switch the channel's DAC off.

Noise is much louder than a pulse at the same volume. Keep ch4 at `0x88` (vol 8) or less unless
the effect really is a big explosion, or the effect will be louder than the BGM.

### Duty Cycle Register (NR21, Ch2 only)
```
Bits 7-6: Wave duty
  00 = 12.5% (thin, buzzy)
  01 = 25%   (hollow, reed-like)
  10 = 50%   (full square wave, most common)
  11 = 75%   (same as 25% inverted)
```

Values: `0x00`, `0x40`, `0x80`, `0xC0`

### Ch2 Note (byte 4)
Not a register value: a note index `0x40 + 2*k`, where k = semitones above C2 (0..71).
GB Studio looks it up in its note table and writes NR23/NR24.

- `0x40` = C2, `0x58` = C3, `0x70` = C4, `0x88` = C5, `0xA0` = C6, `0xB8` = C7
- `0xCE` = B7 (highest valid value)
- Use even values from `0x40` to `0xCE`. **`0xD0` and above run past the table** (`0xD0` plays
  frequency 0, the lowest possible pitch).

### Ch4 Noise Frequency (NR43)
Polynomial counter configuration. Lower value = higher pitch noise.

- `0x20` = White noise / crash
- `0x30-0x40` = Medium noise
- `0x50-0x70` = Filtered / soft noise

## Design Tips

### Impact Sounds
- Start with max volume, fast decay
- Use both channels: pulse for tone, noise for texture
- 2-4 frames, short durations

### Sweeps (jump, power-up)
- Ch2 only, ascending frequency across frames
- 4-8 frames, duration 1 each
- Volume can stay constant or slight decay

### Explosions / Crashes
- Noise channel dominant
- Start loud, long decay over many frames
- Optional low pulse tone underneath

### UI Sounds (confirm, cursor)
- Ch2 only, 1-2 frames
- Clean square wave (duty 0x80)
- Short duration

### Chimes (correct answer, collect)
- Two distinct pitches: low → high
- Longer duration on second note
- Minimal or no noise channel

## GB Studio Integration

In GB Studio, sound effects are played via events:
- **Play Sound Effect**: select the .sav file and effect index (0-59)
- Effects play on Ch2/Ch4, muting the music on the channels the effect uses while it plays
- Ch1 (pulse) and Ch3 (wave) continue playing music uninterrupted
- Multiple .sav files can be used in a project
- Effects don't loop — they play once and stop
