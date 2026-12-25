"""
The line above Start Render (app/estimate.py): what a render makes, how long it takes and when
it would be done, from the logs of earlier runs, which are made here. Nothing starts a render.
"""
import time
from datetime import datetime

import pytest

import estimate
import paths
import presets
import render
import render_queue

# 10000 steps, a frame every 80
SETTINGS = {**presets.load_defaults(), "scenes": "a", "animation_mode": "3D", "image_model": "Limited Palette",
            "width": 512, "height": 512, "cutouts": 50, "gradient_accumulation_steps": 2, "palettes": 9, "ViTL14": False,
            "steps_per_scene": 10000, "steps_per_frame": 80, "pre_animation_steps": 80, "save_every": 0, "frames_per_second": 15}
OUTPUT = "Output: 125 frames, 8.3 s of video at 15 fps (10000 steps)."
NO_TIME = f"{OUTPUT} No finish time yet: no log of a render with this size, models and cutouts."


@pytest.fixture
def add_run(tmp_path, monkeypatch):
    """Adds a run at this speed (steps per second) to an outputs/ folder that starts empty. No
    render is going and nothing is queued; times read "after 2000 s"."""
    monkeypatch.setattr(paths, "OUTPUTS_DIR", tmp_path)
    monkeypatch.setattr(estimate, "_run_speeds", {})
    monkeypatch.setattr(estimate, "_when", lambda seconds: f"after {seconds:.0f} s")
    monkeypatch.setattr(render, "_running", False)
    monkeypatch.setattr(render_queue, "entries", [])

    def add_run(when, speed, steps=10000, **settings):
        run, conf, start = tmp_path / when, {**SETTINGS, **settings}, time.time() - steps / speed
        presets.save_yaml(run / ".hydra" / "config.yaml", conf)
        with monkeypatch.context() as m:
            for name, value in {"_render_dir": run, "_render_conf": conf, "_render_start": start, "_render_step": steps,
                                "_progress_start": (start, 0), "_render_first_step": 0, "_render_scene": 0,
                                "_render_end_step": None, "_summary_appended": False, "_log_lines": [], "_log_prefix": ""}.items():
                m.setattr(render, name, value)
            render._append_summary("RENDER COMPLETE")
            render._save_render_log()
        return run / "render.log"
    return add_run


@pytest.fixture
def rendering(add_run, monkeypatch):
    """Has a render of 10000 steps going that has done this many, at 5 steps per second."""
    def rendering(done, **settings):
        for name, value in {"_running": True, "_render_conf": {**SETTINGS, **settings}, "_render_step": done, "_render_scene": 0,
                            "_render_first_step": 0, "_render_end_step": None,
                            "_progress_start": (time.time() - done / 5, 0) if done else None}.items():
            monkeypatch.setattr(render, name, value)
    return rendering


def queue(state="waiting", run="", **settings):
    text = presets.yaml.safe_dump({**SETTINGS, **settings})
    render_queue.entries.append({"id": 1, "preset": "sunset", "text": text, "state": state, "run": run, "label": "", "reason": ""})


# ── Before a render ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("settings", [
    pytest.param({}, id="the same"),
    pytest.param({"seed": 7, "scene_suffix": "| text:-1", "gamma": 2, "pre_animation_steps": 0}, id="settings that cost no time"),
    pytest.param({"steps_per_scene": 700}, id="another length"),
    pytest.param({"scenes": "a || b"}, id="more scenes"),
    pytest.param({"steps_per_frame": 160}, id="twice the steps per frame"),
    pytest.param({"vqgan_model": "coco"}, id="the model of another mode"),
    pytest.param({"depth_stabilization_weight": "0"}, id="off, written another way"),
])
def test_the_time_comes_from_a_run_with_the_same_settings(add_run, settings):
    add_run("2026-10-04/11-22-47", 5, **settings)
    assert estimate.estimate(SETTINGS) == f"{OUTPUT} Takes about 33m: done after 2000 s if started now."


@pytest.mark.parametrize("settings", [
    pytest.param({"width": 256}, id="size"),
    pytest.param({"cutouts": 40}, id="cutouts"),
    pytest.param({"gradient_accumulation_steps": 1}, id="gradient accumulation"),
    pytest.param({"ViTL14": True}, id="CLIP models"),
    pytest.param({"animation_mode": "2D"}, id="animation mode"),
    pytest.param({"image_model": "Unlimited Palette"}, id="image model"),
    pytest.param({"palettes": 3}, id="palettes"),
    pytest.param({"flow_stabilization_weight": "1"}, id="a loss that needs a model"),
    pytest.param({"steps_per_frame": 200}, id="far more steps per frame"),
    pytest.param({"steps_per_frame": 30}, id="far fewer steps per frame"),
])
def test_other_runs_give_no_time(add_run, settings):
    add_run("2026-10-04/11-22-47", 5, **settings)
    assert estimate.estimate(SETTINGS) == NO_TIME


def test_the_newest_run_counts(add_run):
    add_run("2026-10-04/11-22-47", 5)
    add_run("2026-10-05/09-10-11", 2)
    log = add_run("2026-10-05/20-01-02", 4)
    add_run("2026-10-06/08-00-00", 1, cutouts=40)
    assert estimate.estimate(SETTINGS).endswith("Takes about 42m: done after 2500 s if started now.")
    # Resume Render adds to a run's log
    summary = log.read_text(encoding="utf-8").replace("4.00 step/s", "8.00 step/s")
    log.write_text(log.read_text(encoding="utf-8") + summary, encoding="utf-8")
    assert estimate.estimate(SETTINGS).endswith("Takes about 21m: done after 1250 s if started now.")


def test_runs_that_dont_count(add_run):
    add_run("2026-10-04/11-22-47", 5, steps=300)  # the first steps are slower
    add_run("2026-10-04/12-00-00", 5).unlink()
    add_run("2026-10-04/13-00-00", 5).write_text("Preset: sunset\nRENDER STOPPED\n", encoding="utf-8")
    (add_run("2026-10-04/14-00-00", 5).parent / ".hydra" / "config.yaml").unlink()
    assert estimate.estimate(SETTINGS) == NO_TIME


def test_a_clip_ends_the_render(add_run, monkeypatch):
    monkeypatch.setattr(render, "_probe", lambda path: {"duration": 9.6, "fps": 30.0} if path == "clip.mov" else None)
    clip = {**SETTINGS, "animation_mode": "Video Source", "video_path": ' "clip.mov" ', "steps_per_scene": 50000, "frames_per_second": 30}
    add_run("2026-10-04/11-22-47", 4.8, **clip)
    assert estimate.estimate(clip) == ("Output: about 288 frames, 9.6 s of video at 30 fps (about 23040 steps). "
                                       "Takes about 1h 20m: done after 4800 s if started now.")
    assert estimate.estimate({**clip, "video_path": "gone.mov"}) == ""


@pytest.mark.parametrize("field", ["steps_per_scene", "steps_per_frame", "frames_per_second"])
@pytest.mark.parametrize("value", [None, 0])
def test_no_line_for_incomplete_settings(add_run, field, value):
    add_run("2026-10-04/11-22-47", 5)
    assert estimate.estimate({**SETTINGS, field: value}) == ""


# ── While a render runs ─────────────────────────────────────────────────────


def test_it_waits_for_the_render_and_the_queue(add_run, rendering):
    add_run("2026-10-04/11-22-47", 4)
    add_run("2026-10-04/12-22-47", 2, cutouts=40)
    rendering(0)
    assert estimate.estimate(SETTINGS) == f"{OUTPUT} Takes about 42m: done after 5000 s if added to the queue now."
    rendering(2000)  # by now its own speed counts, and it has 8000 steps left
    assert estimate.estimate(SETTINGS) == f"{OUTPUT} Takes about 33m: done after 3600 s if added to the queue now."
    queue(cutouts=40, steps_per_scene=1000)
    queue(steps_per_scene=2000)
    queue(state="failed")  # waits for Start Queue
    assert estimate.estimate(SETTINGS).endswith("Takes about 33m: done after 4500 s if added to the queue now.")


@pytest.mark.parametrize("waiting", [
    pytest.param({"cutouts": 60}, id="one without a known speed"),
    pytest.param({"run": "outputs/2026-10-04/11-22-47"}, id="one that goes on from a backup"),
])
def test_when_the_wait_isnt_known(add_run, rendering, waiting):
    add_run("2026-10-04/11-22-47", 5)
    rendering(2000)
    queue(**waiting)
    assert estimate.estimate(SETTINGS) == f"{OUTPUT} Takes about 33m, after the renders before it."


# ── What the page has to follow ─────────────────────────────────────────────


class Reads(dict):
    """Settings that note which of them are read."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.read = set()

    def get(self, key, default=None):
        self.read.add(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.read.add(key)
        return super().__getitem__(key)


@pytest.mark.parametrize("settings", [
    {}, {"image_model": "VQGAN"}, {"width": -1}, {"animation_mode": "Video Source", "video_path": "clip.mov", "height": -1}])
def test_fields_lists_every_setting_it_reads(add_run, monkeypatch, settings):
    """The page works the line out again when one of them changes, or the number of scenes."""
    monkeypatch.setattr(render, "_probe", lambda path: {"duration": 9.6})
    conf = Reads({**SETTINGS, **settings})
    assert estimate._estimate(conf)
    assert conf.read - {"scenes"} <= set(estimate.FIELDS)
    assert set(estimate.FIELDS) <= presets.CONF_KEYS


# ── Times ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("hours, text", [
    (0.5, "around 17:45"),
    (7, "tomorrow around 00:15"),
    (48, "Saturday around 17:15"),
    (24 * 7, "October 8 around 17:15"),
])
def test_when(hours, text):
    assert estimate._when(hours * 3600, now=datetime(2026, 10, 1, 17, 15)) == text


@pytest.mark.parametrize("seconds, text", [(20, "1m"), (1200, "20m"), (3590, "1h 0m"), (4800, "1h 20m"), (90000, "25h 0m")])
def test_duration(seconds, text):
    assert estimate._duration(seconds) == text
