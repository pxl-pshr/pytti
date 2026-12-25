"""
What a render makes, how long it takes and when it would be done, for the line above Start
Render. The time comes from the speed of the last render with the same settings.
"""
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import paths
from presets import CLIP_MODELS, _clean_path, _num, _weight_value
import render
import render_queue
from runs import _subdirs

# The settings the line depends on, besides the number of scenes. These give its frames and steps:
_OUTPUT_FIELDS = ("animation_mode", "video_path", "steps_per_scene", "steps_per_frame", "pre_animation_steps",
                  "save_every", "frames_per_second", "frame_stride")
# and these decide how long a step takes; the others change it little
_SIZE_FIELDS = ("width", "height", "pixel_size", "cutouts", "gradient_accumulation_steps")
_PALETTE_FIELDS = ("palettes", "palette_size")
_LOSS_FIELDS = ("depth_stabilization_weight", "flow_stabilization_weight")
FIELDS = (*_OUTPUT_FIELDS, "image_model", "vqgan_model", *_SIZE_FIELDS, *_PALETTE_FIELDS, *CLIP_MODELS, *_LOSS_FIELDS, "init_image")

# A render's speed counts from this many steps on, as the first ones are slower
_ENOUGH_STEPS = 500
_run_speeds: dict[Path, tuple] = {}  # run folder -> (the time of its render.log, what _read_speed found)


def _speed_key(conf: dict) -> tuple:
    """The settings that decide how long a step takes, to compare renders by."""
    model = conf.get("image_model")
    key = [model, conf.get("animation_mode") or "off"]
    key += [_num(conf.get(name), None) for name in _SIZE_FIELDS]
    key += [bool(conf.get(name)) for name in CLIP_MODELS]
    key += [bool(_weight_value(conf.get(name))) for name in _LOSS_FIELDS]
    if model == "Limited Palette":
        key += [_num(conf.get(name), None) for name in _PALETTE_FIELDS]
    elif model == "VQGAN":
        key.append(conf.get("vqgan_model"))
    if -1 in (conf.get("width"), conf.get("height")):  # the shape follows the init image or the clip
        key += [_clean_path(str(conf.get(name) or "")) for name in ("init_image", "video_path")]
    return tuple(key)


def _steps_per_frame(conf: dict) -> float:
    return max(1, _num(conf.get("steps_per_frame"), 1))


def _read_speed(run_dir: Path) -> tuple | None:
    """(steps per second, its _speed_key, its steps per frame) of a run, from the summary that
    ends its log; None if it has none or did too few steps."""
    try:
        log = (run_dir / "render.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    steps = re.findall(r"^  Steps: +(\d+) /", log, re.MULTILINE)
    speeds = re.findall(r"^  Avg speed: +(\d+\.\d+) step/s", log, re.MULTILINE)
    conf = render._run_settings(run_dir)
    if not (steps and speeds and conf) or int(steps[-1]) < _ENOUGH_STEPS or not float(speeds[-1]):
        return None
    return float(speeds[-1]), _speed_key(conf), _steps_per_frame(conf)


def _known_speeds():
    """What _read_speed gives, for the current render so far and then for each run, newest first."""
    start = render._progress_start
    if render._running and start:
        steps, seconds = render._render_progress()[1] - start[1], time.time() - start[0]
        if steps >= _ENOUGH_STEPS and seconds > 0:
            yield steps / seconds, _speed_key(render._render_conf), _steps_per_frame(render._render_conf)
    for day_dir in _subdirs(paths.OUTPUTS_DIR, reverse=True):
        for run_dir in _subdirs(day_dir, reverse=True):
            try:
                changed = (run_dir / "render.log").stat().st_mtime_ns
            except OSError:
                continue  # it hasn't ended, or PyTTI was cut off
            if run_dir not in _run_speeds or _run_speeds[run_dir][0] != changed:
                _run_speeds[run_dir] = (changed, _read_speed(run_dir))
            if known := _run_speeds[run_dir][1]:
                yield known


def _seconds(conf: dict, done: int = 0) -> float | None:
    """How long a render takes from the step it has done; None without an earlier one to go by."""
    key, per_frame = _speed_key(conf), _steps_per_frame(conf)
    for speed, run_key, run_per_frame in _known_speeds():
        # Each frame takes some time of its own, which counts for more the fewer steps it has
        if run_key == key and 0.5 <= per_frame / run_per_frame <= 2:
            return max(0, render.output(conf)[1] - done) / speed
    return None


def _seconds_before() -> float | None:
    """How long the current render and those waiting in the queue still take; None if that isn't
    known for one of them."""
    times = [_seconds(render._render_conf, render._render_progress()[1])]
    for entry in render_queue.in_state("waiting"):
        # One that was cut off goes on from its newest backup
        times.append(None if entry["run"] else _seconds(render_queue.settings(entry)))
    return None if None in times else sum(times)


def _duration(seconds: float) -> str:
    minutes = max(1, round(seconds / 60))
    return f"{minutes // 60}h {minutes % 60}m" if minutes >= 60 else f"{minutes}m"


def _when(seconds: float, now: datetime | None = None) -> str:
    """The time that many seconds from now, such as "around 17:45" or "tomorrow around 03:20"."""
    now = now or datetime.now()
    then = now + timedelta(seconds=seconds)
    days = (then.date() - now.date()).days
    day = "" if days == 0 else "tomorrow " if days == 1 else f"{then:%A} " if days < 7 else f"{then:%B} {then.day} "
    return f"{day}around {then:%H:%M}"


def estimate(conf: dict) -> str:
    """The line above Start Render, for the settings on the page; "" if they are incomplete, or
    if working it out fails."""
    try:
        return _estimate(conf)
    except Exception:
        return ""


def _estimate(conf: dict) -> str:
    if any(_num(conf.get(name), 0) < 1 for name in ("steps_per_scene", "steps_per_frame", "frames_per_second")):
        return ""
    if conf.get("animation_mode") == "Video Source" and not render._clip(conf):
        return ""  # how much it makes depends on the clip
    output = render.output_text(conf)
    seconds = _seconds(conf)
    if seconds is None:
        return f"{output} No finish time yet: no log of a render with this size, models and cutouts."
    takes = f"{output} Takes about {_duration(seconds)}"
    if not render._running:
        return f"{takes}: done {_when(seconds)} if started now."
    before = _seconds_before()
    if before is None:
        return f"{takes}, after the renders before it."
    return f"{takes}: done {_when(before + seconds)} if added to the queue now."
