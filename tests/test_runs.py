"""
Encode Video (app/runs.py): which of a run's frames go into the video, on runs made here. A
stand-in for ffmpeg writes the frames it is given to the video file as they are.
"""
import re
import subprocess
import sys
from types import SimpleNamespace

import pytest

import presets
import render
import runs

FFMPEG = """
import sys
frames = sys.stdin.buffer.read()
open(sys.argv[-1], "wb").write(frames)
print("frame=", frames.count(b"IEND"), file=sys.stderr)
"""


@pytest.fixture
def make_run(tmp_path, monkeypatch):
    """Makes a run with frames 1 to frames of namespace harbor, and gives its folder and what
    encodes it: encode(skip_warm_up) returns (message, the numbers of the frames in the video)."""
    (tmp_path / "ffmpeg.py").write_text(FFMPEG, encoding="utf-8")
    popen = subprocess.Popen
    monkeypatch.setattr(subprocess, "Popen", lambda args, **kwargs: popen([sys.executable, str(tmp_path / "ffmpeg.py"), *args[1:]], **kwargs))
    monkeypatch.setattr(runs, "_ffmpeg_exe", lambda: "ffmpeg")
    monkeypatch.setattr(render, "_running", False)

    def make_run(frames, **settings):
        run = tmp_path / "outputs" / "2026-10-04" / "11-22-47"
        folder = run / "images_out" / "harbor"
        folder.mkdir(parents=True)
        presets.save_yaml(run / ".hydra" / "config.yaml", settings)
        for n in range(1, frames + 1):
            (folder / f"harbor_{n}.png").write_bytes(b"frame %d " % n + runs._PNG_END)

        def encode(skip_warm_up):
            message = runs.encode_video(str(folder), 30, "MP4 (H.264)", skip_warm_up)
            video = re.search(r"→ (\S+)", message)
            return message, [int(n) for n in re.findall(rb"frame (\d+)", (run / video[1]).read_bytes())] if video else []
        return SimpleNamespace(folder=run, encode=encode)
    return make_run


def last_still(pre, save_every):
    """The number of the last frame saved before the camera or clip moves, going through a
    render as pytti does: a step first saves a frame, then moves; 0 if none is."""
    frame = 0
    for i in range(pre + 1):
        if i > 0 and (i + 1) % save_every == 0:
            frame = (i + 1) // save_every
    return frame


@pytest.mark.parametrize("per_frame", [1, 2, 7, 80])
@pytest.mark.parametrize("save_every", [0, 1, 5, 80])  # 0: every frame
def test_the_motion_starts_from_the_first_frame_left(monkeypatch, per_frame, save_every):
    for pre in range(3 * per_frame + 2):
        conf = {"animation_mode": "3D", "steps_per_frame": per_frame, "pre_animation_steps": pre, "save_every": save_every}
        monkeypatch.setattr(runs, "_run_settings", lambda run: conf)
        assert runs._warm_up_frames(None) == max(0, last_still(pre, save_every or per_frame) - 1), pre


WARM_UP = {"animation_mode": "3D", "steps_per_frame": 30, "pre_animation_steps": 600, "save_every": 0}


def test_leaving_out_the_warm_up(make_run):
    """Frames 1 to 20 are saved before the camera moves, and the motion starts from the 20th.
    The video gets a name of its own, so it doesn't replace the one with all of the frames."""
    run = make_run(30, **WARM_UP)
    message, frames = run.encode(False)
    assert frames == list(range(1, 31)) and message.startswith("Encoded 30 frames → harbor_30fps.mp4\n") and "warm-up" not in message
    message, frames = run.encode(True)
    assert frames == list(range(20, 31)) and message.startswith("Encoded 11 frames → harbor_30fps_no_warmup.mp4\n")
    assert message.endswith("\nLeft out 19 warm-up frames.")
    assert sorted(path.name for path in run.folder.glob("*.mp4")) == ["harbor_30fps.mp4", "harbor_30fps_no_warmup.mp4"]


@pytest.mark.parametrize("settings", [
    pytest.param({**WARM_UP, "pre_animation_steps": 30}, id="a warm-up of one frame"),
    pytest.param({**WARM_UP, "pre_animation_steps": 0}, id="no warm-up"),
    pytest.param({**WARM_UP, "animation_mode": "off"}, id="nothing moves"),
    pytest.param({**WARM_UP, "animation_mode": False}, id="off, as YAML reads it"),
])
def test_runs_without_warm_up_frames(make_run, settings):
    message, frames = make_run(9, **settings).encode(True)
    assert frames == list(range(1, 10)) and message.startswith("Encoded 9 frames → harbor_30fps.mp4\n")
    assert message.endswith("\nThis run has no warm-up frames to leave out.")


def test_a_run_stopped_during_its_warm_up(make_run):
    run = make_run(12, **WARM_UP)
    message, frames = run.encode(True)
    assert frames == [] and "has only warm-up frames" in message and not list(run.folder.glob("*.mp4"))
    assert run.encode(False)[1] == list(range(1, 13))
