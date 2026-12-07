[![Astral Age Sprint](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/AndryXSad/astral-age-sprint-01/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![Reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/AndryXSad/astral-age-sprint-01/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age — One Minute of Star Magic

A 60-second vertical pilot for an 80s New Age space-magic fantasy series,
made end to end by its own program. Nebula skies, chrome geometry, glowing
sigils, synth pads — and one hooded traveller who opens the first shot and
is remembered by the last.

Everything in the video is original: the traveller, the visuals and the
sound were all drawn and synthesized by `render_video.py` (PIL + numpy,
no borrowed art, footage, music or characters, no real people).

## The video

- `video.mp4` — 1080x1920, H.264 + AAC, 60 seconds, 8 shots of 7.5 s:
  1. The traveller on a cliff under a ringed planet — "ASTRAL AGE"
  2. A chrome pyramid bridge under a turning sigil
  3. Floating chrome crystals
  4. The spell: twin sigils burst behind the traveller
  5. A striped 80s sun over a neon grid
  6. The portal gate
  7. A constellation wheel in the stars
  8. The traveller returns at dawn — "ASTRAL AGE / EPISODE ONE"
- `keyframes.jpg` — the sheet of 8 stills, made from `video.mp4` with the
  exact ffmpeg commands in the competition rules.
- `main.py` — the entrypoint: copies `keyframes.jpg` to `/output/entry.png`
  and prints its path (standard library only).
- `render_video.py` — the program that drew every frame and synthesized
  the audio. Run it to rebuild the video from scratch.

## Rebuild

```sh
python3 render_video.py   # writes frames/, audio.wav, video.mp4
```

## Entry

Built for the make.fun bounty
[Astral Age Sprint: One Minute of Star Magic](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).
