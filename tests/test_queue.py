"""
The render queue: app/render_queue.py's list and app/render.py starting one render after another,
as Add to Queue, Start Queue, Remove and Stop Render do. Renders are run by a stand-in for pytti
that saves small files as frames and backups, so nothing needs a GPU.
"""
import json
import subprocess
import sys
import textwrap
import time
from types import SimpleNamespace

import pytest

import paths
import presets
import render
import render_queue
import ui

# Reads its settings when the file "read" is there, as pytti does some seconds after it starts, saves
# two frames, and ends as the file named after its prompt says: an exit code, after more frames for 0
STAND_IN = """
import sys, time, zipfile
from pathlib import Path
import yaml

def wait_for(name):
    while not Path("gates", name).exists():
        time.sleep(0.01)
    time.sleep(0.02)
    return Path("gates", name).read_text()

args = dict(arg.lstrip("+").split("=", 1) for arg in sys.argv[1:])
wait_for("read")
conf = yaml.safe_load(open("config/default.yaml", encoding="utf-8"))
del conf["defaults"]  # as Hydra does
conf.update(yaml.safe_load(open("config/conf/" + args.pop("conf").strip("'") + ".yaml", encoding="utf-8")))
run = Path(args.pop("hydra.run.dir").strip("'"))
conf.update({key: yaml.safe_load(value) for key, value in args.items()})
prompt, namespace = conf["scenes"], conf["file_namespace"]
print("Running prompt:", prompt, flush=True)
(run / ".hydra").mkdir(parents=True, exist_ok=True)
(run / ".hydra" / "config.yaml").write_text(yaml.safe_dump(conf), encoding="utf-8")
frames, backup = run / "images_out" / namespace, run / "backup" / namespace
frames.mkdir(parents=True, exist_ok=True)
backup.mkdir(parents=True, exist_ok=True)
first = len(list(frames.glob("*.png"))) + 1

def save(frame):
    (frames / f"{namespace}_{frame}.png").write_bytes(b"")
    if "no backup" not in prompt:
        with zipfile.ZipFile(backup / f"{namespace}_{frame}.bak", "w") as z:
            z.writestr("archive/data.pkl", b"x")

if "no frames" not in prompt:
    for frame in (first, first + 1):
        save(frame)
Path("gates", "saved " + prompt).write_text("")
code = int(wait_for(prompt))
if code == 0:
    for frame in range(first + 2, conf["steps_per_scene"] // conf["steps_per_frame"] + 1):
        save(frame)
sys.exit(code)
"""


def until(true, what):
    """Wait for something a render does; what says what for."""
    end = time.monotonic() + 8
    while not true():
        assert time.monotonic() < end, f"waited 8 s for {what}"
        time.sleep(0.005)


@pytest.fixture(scope="module")
def page():
    """The page: its callbacks by name, and every callback."""
    demo = ui.make_ui()
    return SimpleNamespace(callbacks={fn.name: fn for fn in demo.fns.values()}, fns=demo.fns, blocks=demo.blocks)


@pytest.fixture(scope="module")
def labels(page):
    """The labels of the settings' fields on the page."""
    return {key: field.label for key, field in zip(presets.CONF_FIELDS, page.callbacks["load_existing"].outputs)}


@pytest.fixture
def app(tmp_path, monkeypatch, labels):
    """The app in a folder of its own, with the stand-in for pytti, and what a test does with it."""
    conf_dir, gates = tmp_path / "config" / "conf", tmp_path / "gates"
    conf_dir.mkdir(parents=True)
    gates.mkdir()
    (gates / "read").write_text("")
    (tmp_path / "config" / "default.yaml").write_bytes(paths.DEFAULT_YAML.read_bytes())
    (tmp_path / "stand_in.py").write_text(textwrap.dedent(STAND_IN), encoding="utf-8")
    for name, folder in {"ROOT": tmp_path, "CONFIG_DIR": conf_dir.parent, "CONF_DIR": conf_dir,
                         "DEFAULT_YAML": conf_dir.parent / "default.yaml", "OUTPUTS_DIR": tmp_path / "outputs"}.items():
        monkeypatch.setattr(paths, name, folder)
    popen, launches = subprocess.Popen, []

    class Popen(popen):
        """Runs the stand-in wherever pytti would run."""
        def __init__(self, args, *rest, **kwargs):
            if "pytti.workhorse" in args:
                launches.append(render._running)
                args = [sys.executable, str(tmp_path / "stand_in.py"), *args[args.index("pytti.workhorse") + 1:]]
            super().__init__(args, *rest, **kwargs)
    monkeypatch.setattr(subprocess, "Popen", Popen)
    monkeypatch.setattr(render, "_ffmpeg_exe", lambda: None)
    monkeypatch.setattr(render, "preflight", lambda conf: ([], ["Output: some frames."]))
    monkeypatch.setattr(render, "_PAUSE_AFTER_FAILURE", 0)
    for module, state in ((render, {"_proc": None, "_running": False, "_render_dir": None, "_render_conf": None,
                                    "_render_status": None, "_stop_requested": False, "_log_lines": []}),
                          (render_queue, {"entries": [], "version": 0, "finished": [], "news": (0, ""), "_last_id": 0,
                                          "labels": labels})):
        for name, value in state.items():
            monkeypatch.setattr(module, name, value)

    def preset(prompt, name="sunset", **settings):
        """Save a preset as the page does: 5 frames unless settings say otherwise."""
        presets.save_yaml(conf_dir / f"{name}.yaml", {
            "scenes": prompt, "steps_per_scene": 50, "steps_per_frame": 10, "file_namespace": "default",
            "animation_mode": "off", "backups": 0, "seed": presets.RANDOM_SEED, **settings}, header="# @package _global_\n")
        return f"{name}.yaml"

    def end(prompt, code=0):
        """Let the render of this prompt end once it has saved its first frames, and wait until the app has noted it."""
        until((gates / f"saved {prompt}").exists, f"{prompt} to render")
        (gates / f"saved {prompt}").unlink()
        proc = render._proc
        (gates / prompt).write_text(str(code))
        until(lambda: render._proc is not proc or not render._running, f"{prompt} to end")
        with render._proc_lock:  # held until the queue has gone on
            (gates / prompt).unlink()

    def rendering(prompt):
        until((gates / f"saved {prompt}").exists, f"{prompt} to render")

    def runs():
        """The settings each run was rendered with, oldest first."""
        return [presets.load_yaml(path) for path in sorted(tmp_path.glob("outputs/*/*/.hydra/config.yaml"), key=lambda p: p.stat().st_ctime_ns)]

    def waiting():
        return [text for text, _ in render_queue.choices(render._render_conf)]

    yield SimpleNamespace(folder=tmp_path, gates=gates, preset=preset, end=end, rendering=rendering, runs=runs,
                          waiting=waiting, launches=launches)
    render.stop_render()
    if render._proc:
        render._proc.wait(timeout=20)


def log_of(run):
    return (paths.ROOT / run / "render.log").read_text(encoding="utf-8")


# ── One render after another ────────────────────────────────────────────────


def test_each_preset_renders_as_it_was_added(app):
    """The same preset is changed and added twice while it renders; each render keeps its own
    settings, and the page never sees a moment without a render in between."""
    assert render.start_render(app.preset("red", cutouts=40)) == "Render started."
    assert render.queue_render(app.preset("green", cutouts=40)) == "Added sunset to the queue. It starts when the current render is done."
    assert render.queue_render(app.preset("green blue", cutouts=60)) == "Added sunset to the queue. It starts after the current render and 1 more."
    app.preset("changed later", cutouts=20)
    assert app.waiting() == ["1. sunset (Scenes red → green)", "2. sunset (Scenes green → green blue, Cutouts 40 → 60)"]

    app.end("red")
    assert render._running and app.waiting() == ["1. sunset (Scenes green → green blue, Cutouts 40 → 60)"]
    assert render_queue.news[1] == "Now rendering from the queue: sunset (Scenes red → green)."
    app.end("green")
    assert render._running and app.waiting() == []
    app.end("green blue")
    assert not render._running and render._render_status == "Render complete." and render_queue.entries == []

    assert [(run["scenes"], run["cutouts"]) for run in app.runs()] == [("red", 40), ("green", 40), ("green blue", 60)]
    assert app.launches == [False, True, True]
    assert len({run["seed"] for run in app.runs()}) == 3  # each got a random seed of its own
    assert all(run["backups"] == render.MIN_BACKUPS for run in app.runs())
    names = [line.split("  ")[1].split(" in ")[0] for line in render_queue.finished]
    assert names == ["sunset: 5 frames", "sunset (Scenes red → green): 5 frames", "sunset (Scenes green → green blue, Cutouts 40 → 60): 5 frames"]
    logs = [log_of(line.split("  ")[0].join(("outputs/", ""))) for line in render_queue.finished]
    assert [log.splitlines()[0] for log in logs] == [
        "Preset: sunset", "Preset: sunset (Scenes red → green), from the queue",
        "Preset: sunset (Scenes green → green blue, Cutouts 40 → 60), from the queue"]
    assert all("\nRENDER COMPLETE\n" in log for log in logs)


def test_a_preset_can_change_before_its_render_reads_it(app):
    """pytti reads its settings some seconds after it starts, and the preset can be changed by then."""
    (app.gates / "read").unlink()
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    (app.gates / "read").write_text("")
    app.end("red")
    app.end("green")
    assert [run["scenes"] for run in app.runs()] == ["red", "green"]


def test_a_queued_render_reads_the_file_start_render_would(app):
    """Not a rewritten copy, in which YAML could give a value another type."""
    render.start_render(app.preset("red"))
    text = "# @package _global_\nscenes: green\nsteps_per_scene: 50\nsteps_per_frame: 10\nseed: 7\ndirect_init_weight: '1e-3'  # quoted: text\n"
    (paths.CONF_DIR / "by hand.yaml").write_text(text, encoding="utf-8")
    render.queue_render("by hand.yaml")
    app.end("red")
    assert (paths.CONF_DIR / "_render.yaml").read_text(encoding="utf-8") == text
    app.end("green")
    assert app.runs()[1]["seed"] == 7 and app.runs()[1]["direct_init_weight"] == "1e-3"


def test_add_to_queue_starts_at_once_when_nothing_waits(app):
    assert render.queue_render(app.preset("red")) == "Render started."
    assert render._running and app.waiting() == []
    app.end("red")
    assert not render._running and render_queue.entries == [] and len(render_queue.finished) == 1


def test_a_render_without_a_queue_is_not_listed(app):
    render.start_render(app.preset("red"))
    app.end("red")
    assert render_queue.finished == [] and render_queue.news == (0, "") and render._render_status == "Render complete."


def test_a_warning_shows_when_a_render_is_added(app, monkeypatch):
    render.start_render(app.preset("red"))
    monkeypatch.setattr(render, "preflight", lambda conf: ([f"{conf['cutouts']} cutouts, {conf['gamma']} gamma."], []))
    assert render.queue_render(app.preset("green", cutouts=8)) == (
        "Added sunset to the queue. It starts when the current render is done. 8 cutouts, 1.5 gamma.")


# ── Renders that fail ───────────────────────────────────────────────────────


def test_a_failed_render_lets_the_next_one_start_and_goes_on_later(app):
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    render.queue_render(app.preset("blue"))
    app.end("red")
    app.end("green", 1)
    assert app.waiting() == ["1. sunset (Scenes red → green), failed: exit code 1 after 2 frames"]
    failed_run = render_queue.in_state("failed")[0]["run"]
    app.end("blue")
    assert not render._running  # the failed one isn't tried again by itself
    assert render._render_status == "Render complete. 1 render in the queue failed; Start Queue tries again."

    assert render.start_queue() == (
        f"Now rendering from the queue: sunset (Scenes red → green). Resuming the render in {failed_run} from frame 2 of 5.")
    assert app.waiting() == [] and render_queue.find(failed_run)["state"] == "rendering"
    app.end("green")
    assert render_queue.entries == [] and render._render_status == "Render complete."
    assert [run["scenes"] for run in app.runs()] == ["red", "green", "blue"]  # it went on in its own folder
    assert [line.split("  ")[1].split(" in ")[0] for line in render_queue.finished] == [
        "sunset: 5 frames", "sunset (Scenes green → blue): 5 frames", "sunset (Scenes red → green): 5 frames"]


def test_a_failed_render_without_a_backup_starts_over(app):
    render.queue_render(app.preset("no backup"))
    app.end("no backup", 1)
    assert render._render_status == "Render ended (exit code 1). 1 render in the queue failed; Start Queue tries again."
    assert render.start_queue().startswith("Now rendering from the queue: sunset (")
    app.end("no backup")
    assert len(app.runs()) == 2 and render_queue.entries == []


def test_a_render_that_cant_go_on_right_now_is_not_started_over(app, monkeypatch):
    """It would make the frames it has again; Start Queue goes on with it once the problem is gone."""
    render.queue_render(app.preset("red"))
    app.end("red", 1)
    run, save_yaml = render_queue.entries[0]["run"], render.save_yaml

    def fail(*args, **kwargs):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(render, "save_yaml", fail)
    assert render.start_queue() == "The render couldn't start: Could not write config/conf/_resume.yaml: Permission denied."
    assert app.waiting() == ["1. sunset (red), failed: Could not write config/conf/_resume.yaml: Permission denied."]
    monkeypatch.setattr(render, "save_yaml", save_yaml)
    assert render.start_queue() == f"Now rendering from the queue: sunset (red). Resuming the render in {run} from frame 2 of 5."
    app.end("red")
    assert len(app.runs()) == 1 and render_queue.entries == []


def test_a_failed_render_started_by_hand_is_listed(app):
    """It isn't in the queue, and the next render's status would hide how it ended."""
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    app.end("red", 3)
    assert render._running and app.waiting() == []
    assert render_queue.finished[0].endswith("  sunset: failed (exit code 3) after 2 frames")


def test_a_failed_render_resumed_by_hand_leaves_the_queue(app):
    render.queue_render(app.preset("red"))
    app.end("red", 1)
    run = render_queue.entries[0]["run"]
    assert render.resume_render(paths.ROOT / run, render_queue.labels) == f"Resuming the render in {run} from frame 2 of 5."
    assert app.waiting() == []
    app.end("red")
    assert render_queue.entries == [] and render_queue.finished[0].split(" in ")[0].endswith("  sunset (red): 5 frames")


def test_a_file_that_is_gone_by_then(app):
    image = app.folder / "init.png"
    image.write_bytes(b"")
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green", init_image=str(image)))
    render.queue_render(app.preset("blue"))
    image.unlink()
    app.end("red")
    assert app.waiting() == [f"1. sunset (Scenes red → green, Init Image Path blank → init.png), failed: File not found: {image} (Init Image Path)."]
    app.end("blue")
    assert render.start_queue() == f"The render couldn't start: File not found: {image} (Init Image Path)."
    assert not render._running
    image.write_bytes(b"")
    assert render.start_queue().startswith("Now rendering from the queue: sunset (")


@pytest.mark.parametrize("settings, reason", [
    pytest.param({"animation_mode": "2D", "translate_x": "np.lib.x"}, "could run code on this PC", id="code"),
    pytest.param({"direct_image_prompts": [1, 2]}, "Its settings can't be checked (", id="a list where text belongs"),
])
def test_an_edited_queue_file(app, settings, reason):
    """The file can be edited, so a queued preset is checked again when it starts, and one that
    can't be checked doesn't keep the others from rendering."""
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green", **settings))
    render.queue_render(app.preset("blue"))
    app.end("red")
    assert reason in app.waiting()[0]
    app.end("blue")
    assert not render._running and [run["scenes"] for run in app.runs()] == ["red", "blue"]


def test_python_that_cant_start(app, monkeypatch):
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))

    def fail(*args, **kwargs):
        raise OSError("no such file")
    popen = subprocess.Popen
    monkeypatch.setattr(subprocess, "Popen", fail)
    # Stop Render's taskkill isn't needed here: the render ends by itself
    app.end("red")
    assert not render._running and app.waiting() == ["1. sunset (Scenes red → green), failed: Could not start render: no such file"]
    assert render._render_status == "Render complete. 1 render in the queue failed; Start Queue tries again."
    monkeypatch.setattr(subprocess, "Popen", popen)
    assert render.start_queue().startswith("Now rendering from the queue: sunset (")


# ── Stop Render ─────────────────────────────────────────────────────────────


def test_stop_render_holds_the_queue(app):
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    app.rendering("red")
    assert render.stop_render() == ("Render stopped. Resume Render continues it from frame 2. "
                                    "Start Queue goes on with the render in the queue.")
    render._proc.wait(timeout=20)
    time.sleep(0.3)  # what the end of a render would start, it starts at once
    assert not render._running and app.waiting() == ["1. sunset (Scenes red → green)"] and len(app.launches) == 1
    assert render.queue_render(app.preset("blue")) == "Added sunset to the queue. Press Start Queue to start rendering."
    assert not render._running
    assert render.start_queue().startswith("Now rendering from the queue: sunset (")
    app.end("green")
    app.end("blue")
    assert [run["scenes"] for run in app.runs()] == ["red", "green", "blue"]


def test_the_queue_goes_on_after_a_render_started_by_hand(app):
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    app.rendering("red")
    render.stop_render()
    render.start_render(app.preset("blue"))
    app.end("blue")
    app.end("green")
    assert [run["scenes"] for run in app.runs()] == ["red", "blue", "green"]


def test_stopping_a_render_from_the_queue(app):
    """It leaves the queue if Resume Render can continue it, and stays if its settings would be lost."""
    render.queue_render(app.preset("red"))
    app.rendering("red")
    assert render.stop_render() == "Render stopped. Resume Render continues it from frame 2."
    assert render_queue.entries == []
    render.queue_render(app.preset("no backup"))
    app.rendering("no backup")
    assert render.stop_render() == ("Render stopped. It stays in the queue, as it has no backup to resume from yet. "
                                    "Start Queue goes on with the render in the queue.")
    assert app.waiting() == ["1. sunset (Scenes red → no backup)"]
    assert render.start_queue().startswith("Now rendering from the queue: sunset (")


def test_stop_render_right_after_a_failure(app, monkeypatch):
    """The queue pauses a moment after a failure; Stop Render then keeps the next one from starting."""
    monkeypatch.setattr(render, "_PAUSE_AFTER_FAILURE", 0.6)
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    app.rendering("red")
    (app.gates / "red").write_text("1")
    until(lambda: render._render_status, "red to end")
    assert render._running  # the page keeps following
    render.stop_render()
    time.sleep(1)
    assert not render._running and len(app.launches) == 1 and app.waiting() == ["1. sunset (Scenes red → green)"]


def test_no_pause_when_nothing_waits(app, monkeypatch):
    monkeypatch.setattr(render, "_PAUSE_AFTER_FAILURE", 60)
    render.queue_render(app.preset("red"))
    app.end("red", 1)
    assert not render._running


# ── Closing and reopening PyTTI ─────────────────────────────────────────────


def reopen():
    """Forget everything a restart forgets, and load the queue as launch.bat does."""
    for module, state in ((render, {"_running": False, "_render_dir": None, "_render_conf": None}),
                          (render_queue, {"entries": [], "finished": []})):
        for name, value in state.items():
            setattr(module, name, value)
    render_queue.load()


@pytest.mark.parametrize("crash", [False, True])
def test_closing_pytti_stops_the_render_and_keeps_the_queue(app, crash):
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    render.queue_render(app.preset("blue", cutouts=8))
    app.end("red")
    app.rendering("green")
    run = render_queue.entries[0]["run"]
    render._stop_render_on_exit()
    assert render._proc.poll() is not None
    time.sleep(0.3)
    assert len(app.launches) == 2 and "\nRENDER STOPPED (PyTTI was closed)\n" in log_of(run)

    reopen()
    assert not render._running  # nothing starts by itself
    assert app.waiting() == ["1. sunset (Scenes red → green)", "2. sunset (Scenes green → blue, Cutouts 50 → 8)"]
    app.gates.joinpath("saved green").unlink()
    if crash:  # then nothing saved its log
        (paths.ROOT / run / "render.log").unlink()
    assert render.start_queue() == (
        f"Now rendering from the queue: sunset (Scenes red → green). Resuming the render in {run} from frame 2 of 5.")
    app.end("green")
    app.end("blue")
    assert [run["scenes"] for run in app.runs()] == ["red", "green", "blue"] and render_queue.entries == []


def test_a_crash_loses_nothing(app):
    """The file always holds the queue, the render that runs included."""
    render.queue_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    app.rendering("red")
    saved = json.loads((paths.CONFIG_DIR / "queue.json").read_text(encoding="utf-8"))
    assert [(entry["state"], entry["run"] != "", "scenes: " + color in entry["text"]) for entry, color in zip(saved, ("red", "green"))] == [
        ("rendering", True, True), ("waiting", False, True)]


def test_a_render_that_completed_as_pytti_closed_is_not_repeated(app):
    render.queue_render(app.preset("red"))
    saved = (paths.CONFIG_DIR / "queue.json").read_bytes()
    app.end("red")
    (paths.CONFIG_DIR / "queue.json").write_bytes(saved)
    reopen()
    assert app.waiting() == ["1. sunset (red)"]
    assert render.start_queue() == "Nothing in the queue is left to render."
    assert render_queue.entries == [] and len(app.launches) == 1


@pytest.mark.parametrize("text", [
    pytest.param("", id="empty"),
    pytest.param("[{", id="cut off"),
    pytest.param('{"a": 1}', id="not a list"),
    pytest.param('[1, {}, {"preset": "../x", "text": "scenes: a"}, {"preset": "a", "text": "a: ["}, {"preset": "a", "text": "a: 2026-13-01"}, {"preset": "a"}]', id="no presets"),
])
def test_a_damaged_queue_file(app, text):
    (paths.CONFIG_DIR / "queue.json").write_text(text, encoding="utf-8")
    render_queue.load()
    assert render_queue.entries == []


def test_a_queue_that_cant_be_saved(app, monkeypatch):
    render.start_render(app.preset("red"))

    def fail(*args):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(render_queue.os, "replace", fail)
    assert render.queue_render(app.preset("green")).endswith(
        "The queue couldn't be saved to config/queue.json (Permission denied), so it is lost when PyTTI closes.")
    assert not list(paths.CONFIG_DIR.glob("*.tmp"))
    app.end("red")
    app.end("green")


# ── Remove ──────────────────────────────────────────────────────────────────


def test_remove_from_the_queue(app):
    render.queue_render(app.preset("red"))
    for color in ("green", "blue", "gray"):
        render.queue_render(app.preset(color))
    ids = [entry["id"] for entry in render_queue.entries]
    assert render.remove_from_queue([]) == "Tick the renders to take out of the queue first."
    assert render.remove_from_queue([ids[0]]) == "Tick the renders to take out of the queue first."  # it is rendering
    assert render.remove_from_queue([ids[1], ids[3]]) == "Took 2 renders out of the queue."
    assert app.waiting() == ["1. sunset (Scenes red → blue)"]  # now after red
    render.queue_render(app.preset("white"))
    assert render_queue.entries[-1]["id"] not in ids  # a page that still ticks a removed one can't mean this one
    app.end("red")
    app.end("blue")
    app.end("white")


# ── The Run tab ─────────────────────────────────────────────────────────────


def skipped(update):
    return isinstance(update, dict) and "value" not in update and "visible" not in update


def test_the_run_tab_shows_the_queue(app, page):
    show = page.callbacks["show_queue"].fn
    panel, *_, shown = show([], (0, True))
    assert not panel.visible  # until the queue is used
    render.start_render(app.preset("red"))
    for color in ("green", "blue"):
        render.queue_render(app.preset(color))
    panel, listed, buttons, start, finished, shown = show([], shown)
    first, second = [entry["id"] for entry in render_queue.entries]
    assert panel.visible and listed.choices == [("1. sunset (Scenes red → green)", first), ("2. sunset (Scenes green → blue)", second)]
    assert buttons.visible and not start.visible and not finished.visible and "start by themselves" in listed.info
    assert all(skipped(update) for update in show([], shown))  # nothing changed, so ticks aren't touched

    app.end("red")
    panel, listed, buttons, start, finished, shown = show([first, second], shown)
    assert listed.choices == [("1. sunset (Scenes green → blue)", second)] and listed.value == [second]  # still ticked
    assert finished.visible and "  sunset: 5 frames in " in finished.value
    app.rendering("green")
    render.stop_render()
    panel, listed, buttons, start, finished, shown = show([], shown)
    assert start.visible and listed.info.startswith("Start Queue renders them one after another. ")
    render.remove_from_queue([second])
    panel, listed, buttons, *_ = show([], shown)
    assert panel.visible and not listed.visible and not buttons.visible  # the finished renders are still there


def test_the_page_follows_the_queue(app, page):
    """The page asks every few seconds: it says once which render started, and offers the run that ended for encoding."""
    tick = page.callbacks["tick"]
    status, runs = (tick.outputs.index(block) for block in (page.callbacks["queue_and_timer"].outputs[0], page.callbacks["refresh_encode_list"].outputs[0]))
    render.start_render(app.preset("red"))
    render.queue_render(app.preset("green"))
    shown = tick.fn("default", None, [], (0, False))[-1]
    assert skipped(tick.fn("default", None, [], shown)[status])
    app.end("red")
    app.rendering("green")
    update = tick.fn("default", None, [], shown)
    assert update[status] == "Now rendering from the queue: sunset (Scenes red → green)." and update[3].active
    assert len(update[runs].choices) == 2 and update[0].startswith("Preset: sunset (Scenes red → green), from the queue\n")
    assert skipped(tick.fn("default", None, [], update[-1])[status])  # said once
    app.end("green")
    update = tick.fn("default", None, [], update[-1])
    assert update[status] == "Render complete." and not update[3].active


def test_add_to_queue_saves_the_preset_as_start_render_does(app, page, monkeypatch):
    monkeypatch.setattr(ui, "_last_preset", None)
    start, add = page.callbacks["run_and_activate_timer"], page.callbacks["add_to_queue"]
    assert add.inputs == start.inputs and add.outputs == start.outputs
    app.preset("red")
    values = dict(zip(presets.CONF_FIELDS, page.callbacks["load_existing"].fn("sunset.yaml")))
    stamp = ("sunset.yaml", presets._conf_mtime("sunset.yaml"), None)
    _, status, timer, stamp = start.fn("sunset", {}, stamp, *values.values())
    assert status.startswith("Render started.") and timer.active
    assert start.fn("sunset", {}, stamp, *values.values())[1] == "Already running. To render these settings after it, press Add to Queue."
    values["scenes"] = "green"
    _, status, timer, stamp = add.fn("sunset", {}, stamp, *values.values())
    assert status.startswith("Added sunset to the queue. It starts when the current render is done.") and timer.active
    assert presets.load_conf("sunset.yaml")["scenes"] == "green" and stamp[1] == presets._conf_mtime("sunset.yaml")
    values["cutouts"] = 0
    _, status, timer, _ = add.fn("sunset", {}, stamp, *values.values())
    assert status == "Cutouts must be at least 1." and timer.active and len(render_queue.entries) == 1
    app.end("red")
    app.end("green")


def test_buttons_update_the_queue(page):
    """Whatever a button does to the queue shows at once: the page asks by itself only while a render runs."""
    followed = {page.fns[fn.trigger_after].name for fn in page.fns.values() if fn.name == "show_queue" and fn.trigger_after is not None}
    assert followed == {"run_and_activate_timer", "add_to_queue", "queue_and_timer", "remove_from_queue",
                        "stop_and_deactivate_timer", "resume_last", "resume_picked"}
    assert any(fn.name == "show_queue" and [event for _, event in fn.targets] == ["load"] for fn in page.fns.values())


# ── What a label says ───────────────────────────────────────────────────────

SCENES = "a portrait of a woman with long red hair | soft light:1.5 | film grain"


@pytest.mark.parametrize("before, after, changes", [
    pytest.param({}, {"scenes": SCENES.replace("a woman", "a marble statue")}, "Scenes: …marble statue…", id="words in a prompt"),
    pytest.param({}, {"scenes": SCENES.replace(" | film grain", "")}, "Scenes: without film grain", id="a prompt left out"),
    pytest.param({}, {"scenes": SCENES + " | oil on canvas"}, "Scenes: …oil on canvas", id="a prompt added"),
    pytest.param({}, {"scenes": "x" * 90}, f"Scenes: {'x' * 57}...", id="a long one"),
    pytest.param({}, {"scene_prefix": "a highly detailed oil painting |"}, "Scene Prefix: a highly detailed oil painting", id="saved with a pipe"),
    pytest.param({}, {"cutouts": 60, "ViTL14": True}, "Cutouts 40 → 60, ViT-L/14 off → on", id="number and tick box"),
    pytest.param({"video_path": r"D:\a\one.mov"}, {"video_path": "D:/b/two.mov"}, "Video Path one.mov → two.mov", id="files"),
    pytest.param({}, {"learning_rate": 0.1, "seed": 7}, "Learning Rate blank → 0.1, Seed random → 7", id="blank and random"),
    pytest.param({"seed": 7}, {"gamma": 2}, "Gamma 1 → 2", id="a random seed isn't worth listing"),
    pytest.param({"seed": 7}, {}, "same settings, new random seed", id="only the seed"),
    pytest.param({"seed": 7}, {"seed": 7}, "same settings and seed", id="nothing"),
    pytest.param({"backups": 2}, {"gamma": 2}, "Gamma 1 → 2", id="backups the render raised"),
    pytest.param({}, {"models_parent_dir": "D:/m"}, "models_parent_dir ${user_cache:} → D:/m", id="a setting without a field"),
    pytest.param({}, {"width": 1, "height": 2, "gamma": 3, "cutouts": 4, "pixel_size": 5}, "Width 256 → 1, Height 256 → 2, Cutouts 40 → 4 and 2 more", id="many"),
])
def test_labels(before, after, changes, monkeypatch, labels):
    monkeypatch.setattr(render_queue, "labels", labels)
    settings = {"scenes": SCENES, "seed": presets.RANDOM_SEED, "backups": 0, "width": 256, "height": 256, "gamma": 1,
                "cutouts": 40, "ViTL14": False, "pixel_size": 1}
    entry = {"preset": "sunset", "label": "", "text": presets.yaml.safe_dump({**settings, **after})}
    assert render_queue.label(entry, {**presets.load_defaults(), **settings, **before}) == f"sunset ({changes})"
