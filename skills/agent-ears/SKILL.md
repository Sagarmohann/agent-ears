---
name: agent-ears
description: Hear an audio or video file by measuring it. Reports hits with exact times, tempo and first beat, loudness, quiet parts, tone balance and a level curve, plus a spectrogram image to look at. Use before cutting to music, choosing or trimming a sound, checking that sound effects land on their cues, comparing two mixes, or saying anything about how audio sounds.
---

# Agent ears

You cannot hear. Do not describe a sound from its file name. Measure it, look at the picture, then speak.

```bash
python3 <skill>/scripts/ears.py listen song.wav --png song.png        # everything, plus a spectrogram
python3 <skill>/scripts/ears.py listen film.mp4 --start 42 --dur 8    # one passage, times stay absolute
python3 <skill>/scripts/ears.py sync mix.wav --cues 1.20,3.45,9.00    # did the hits land? exit code 1 if not
python3 <skill>/scripts/ears.py compare old.wav new.wav               # what changed between two mixes
```

Needs ffmpeg and numpy. Files stay on this machine.

## Reading the report

- **hits**: when a listener would tap. `strength` is relative to the strongest hit in the file. `tone` is dark (thump), mid, or bright (tick, hiss).
- **tempo**: beat n falls at `first_beat + n * beat_seconds`. If confidence is marked weak, there is no steady beat: cut on the listed hits, not on a grid. Tempo can come out at half or double what a person would count, so check the grid against the strongest hits.
- **quiet**: 35 dB or more under the loud parts. Good places for a line of speech, a cut, or a splice.
- **level over time**: the shape of the piece. A jump is a drop or a chorus, a slope is a build.
- **energy**: a voice needs room in `mid`. Two sounds that share a band at the same moment hide each other.
- **picture**: vertical lines are hits, horizontal lines are notes, a rising wedge is a riser, a solid haze is noise.

## Working rules

1. Listen to the whole file first, then to the passage that matters.
2. Cut on a hit you measured, not on one you expect from the tempo.
3. After placing sounds, run `sync` on the rendered result, not on your plan.
4. Laptop speakers lose almost everything under 250 Hz. If `sub` and `low` hold most of the energy, warn that it will sound thin there.
5. Say what the numbers cannot tell you. They show timing, level and tone. They do not show whether a sound is beautiful, who is speaking, or what an instrument is. Ask a person to listen when taste decides.
