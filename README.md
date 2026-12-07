[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/huahhhas/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/huahhhas/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

# Astral Age Sprint: One Minute of Star Magic

A 60-second vertical pilot for an 80s New Age space magic fantasy series,
generated end to end by `generate_video.py` (PIL + numpy + ffmpeg, no borrowed
art, music, clips or characters). A hooded traveller crosses a nebula sky, a
ringed chrome planet, crystal spires, a banded sun desert, a glowing sigil
portal, a star tunnel and a floating crystal city — and returns under the
aurora, crystal in hand.

- `video.mp4` — the pilot: 1080x1920, 60 s, H.264 + AAC synth pad.
- `keyframes.jpg` — the 8-still sheet, made from `video.mp4` with the exact
  commands in the competition rules.
- `generate_video.py` — the program that made the video.
- `main.py` — copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png`.

Run the generator with `python3 generate_video.py` (needs Pillow, numpy,
ffmpeg). All visuals and audio are original procedural output.
