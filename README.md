# agent-ears

AI agents can't hear. This gives them the next best thing: it turns any audio or video file into exact times, levels and a picture they can read, so they can cut to music, check sound effects and compare mixes without guessing.

```
$ python3 ears.py listen clicks.wav --top 3
clicks.wav  20.00 s
loudness -24.5 LUFS, true peak -4.6 dBTP, range 0.0 LU
energy   sub 0%  low 0%  low-mid 97%  mid 2%  high 0%
tempo    99.99 BPM, first beat 0.239 s, confidence 0.89
hits     32 found, strongest 3:
     8.650 s  strength 1.00    -8.4 dB  mid
    12.849 s  strength 1.00    -8.2 dB  mid
    17.650 s  strength 1.00    -8.3 dB  mid
```

That is a 100 BPM click track. The full report also lists the quiet parts and a level curve.

| Command | Answers |
|---|---|
| `listen FILE [--png out.png] [--json out.json] [--start S --dur S]` | Where are the hits, the beat, the quiet parts? How loud is it, and how does it build? |
| `sync FILE --cues 1.20,3.45` | Did each sound land on its cue, and how many milliseconds off? |
| `compare A B` | What changed between two versions? |

Everything runs on your own machine. No model, no upload.

## Install

As an agent skill, with the [skills CLI](https://skills.sh):

```bash
npx skills add sagarmohansingh02-cloud/agent-ears
```

Or clone it and use the script directly:

```bash
git clone https://github.com/sagarmohansingh02-cloud/agent-ears
```

It needs Python 3.9+, `numpy` (`pip install numpy`) and [ffmpeg](https://ffmpeg.org) on your PATH.

## What it can't do

It measures timing, level and tone. It does not recognise words, instruments or quality. On music with a loose or changing tempo it says the beat is weak, and it may count at half or double speed.

## Test

```bash
python3 tests/test_ears.py
```

It builds a click track with known answers and checks what the tool reports.

## Credits

The idea of giving an agent ears comes from [earshot](https://github.com/Leonxlnx/earshot) by Leon Lin, which both makes and listens to sound and does far more. agent-ears is a small, separate tool with its own code, for measuring audio only.

## License

[MIT](LICENSE)
