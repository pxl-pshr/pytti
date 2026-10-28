"""
The one-image page (app/restyle.py): the preset it renders from, and what stops a render
before it starts. Nothing starts a render.
"""
import pytest
from PIL import Image

import paths
import presets
import render
import restyle


@pytest.fixture
def picture(tmp_path):
    """Make an image file of a given size."""
    def picture(width=640, height=480):
        path = tmp_path / f"photo {width}x{height}.png"
        Image.new("RGB", (width, height), (120, 90, 60)).save(path)
        return str(path)
    return picture


def build(image, prompt="an oil painting", change=50, size=512, quality="Balanced", style="Limited Palette", **advanced):
    return restyle.build_preset(image, prompt, change, size, quality, style, **advanced)


def test_a_still_image_from_the_picture(picture):
    preset, problems = build(picture())
    assert problems == []
    assert preset["init_image"].endswith("photo 640x480.png")
    assert preset["animation_mode"] == "off" and preset["scenes"] == "an oil painting"
    assert preset["file_namespace"] == restyle.NAMESPACE
    assert preset["steps_per_scene"] == restyle.QUALITY["Balanced"]
    assert preset["steps_per_scene"] % preset["save_every"] == 0  # the last step is saved
    # Only "How much to change it" pulls toward the original; stabilization would too
    assert all(preset[key] == "" for key in presets.CONF_FIELDS if key.endswith("stabilization_weight"))
    assert set(preset) == set(presets.CONF_FIELDS)


@pytest.mark.parametrize("width, height, expected", [
    pytest.param(640, 480, (512, -1), id="landscape"),
    pytest.param(480, 640, (-1, 512), id="portrait"),
    pytest.param(500, 500, (512, -1), id="square"),
])
def test_size_is_the_longer_side(picture, width, height, expected):
    preset, _ = build(picture(width, height))
    assert (preset["width"], preset["height"]) == expected


def test_how_much_to_change_it():
    weights = [float(restyle.keep_weight(change) or 0) for change in range(0, 101, 10)]
    assert weights[0] == restyle.KEEP_WEIGHT and restyle.keep_weight(100) == ""
    assert weights == sorted(weights, reverse=True)


@pytest.mark.parametrize("quality, steps, expected", [
    ("Fast", 0, restyle.QUALITY["Fast"]),
    ("Best", 0, restyle.QUALITY["Best"]),
    ("Fast", 330, 350),  # Advanced steps, rounded up to whole saves
])
def test_steps(picture, quality, steps, expected):
    preset, _ = build(picture(), quality=quality, steps=steps)
    assert preset["steps_per_scene"] == expected


def test_advanced_settings(picture):
    preset, problems = build(picture(), seed="42", cutouts=40, clip_models=["ViTB32"], palette_size=8,
                             palettes=12, accumulation=2)
    assert problems == []
    assert preset["seed"] == 42 and preset["cutouts"] == 40 and preset["gradient_accumulation_steps"] == 2
    assert (preset["palette_size"], preset["palettes"]) == (8, 12)
    assert [key for key in presets.CLIP_MODELS if preset[key]] == ["ViTB32"]
    assert build(picture())[0]["seed"] == presets.RANDOM_SEED


@pytest.mark.parametrize("args, problem", [
    pytest.param({"image": None}, "Drop in an image first", id="no image"),
    pytest.param({"prompt": "  "}, "Describe what to turn the image into", id="no prompt"),
    pytest.param({"clip_models": []}, "Tick at least one CLIP model", id="no CLIP model"),
    pytest.param({"cutouts": 50, "accumulation": 3}, "must be divisible by", id="cutouts and accumulation"),
    pytest.param({"prompt": "a cat:np.os.system('x')"}, "could run code", id="code in the prompt"),
])
def test_what_stops_a_restyle(picture, args, problem):
    args = {"image": picture(), **args}
    preset, problems = build(**args)
    assert preset is None and any(problem in p for p in problems), problems


def test_a_file_that_isnt_an_image(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("not an image")
    preset, problems = build(str(path))
    assert preset is None and "Could not open notes.txt" in problems[0]


def test_start_refuses_without_starting(monkeypatch):
    monkeypatch.setattr(render, "start_render", lambda name: pytest.fail("a render started"))
    assert "Drop in an image first" in restyle.start(None, "a prompt", 50, 512, "Fast", "Limited Palette")


def test_start_renders_the_saved_preset(picture, monkeypatch, tmp_path):
    rendered = []
    monkeypatch.setattr(paths, "CONF_DIR", tmp_path)
    monkeypatch.setattr(render, "_running", False)
    monkeypatch.setattr(render, "_start", lambda text, title, label: rendered.append(text) or (True, "Render started."))
    assert restyle.start(picture(), "an oil painting", 50, 512, "Balanced", "Limited Palette") == "Render started."
    assert "an oil painting" in rendered[0]


def test_the_page_builds():
    demo = restyle.make_ui()
    names = {fn.name for fn in demo.fns.values()}
    assert {"go_clicked", "add_clicked", "tick", "stop_clicked", "run_clicked", "clear_clicked",
            "restyle_result", "open_folder"} <= names


class Started(list):
    """The prompts of the renders started, in order."""


@pytest.fixture
def queue(monkeypatch, tmp_path):
    """An empty queue whose renders only record their prompt; .end(status) ends the one rendering."""
    monkeypatch.setattr(restyle, "_queue", [])
    monkeypatch.setattr(restyle, "_current", None)
    monkeypatch.setattr(restyle, "_paused", False)
    monkeypatch.setattr(restyle, "_start_worker", lambda: None)  # the tests call _advance themselves
    monkeypatch.setattr(paths, "CONF_DIR", tmp_path)
    monkeypatch.setattr(render, "_running", False)
    monkeypatch.setattr(render, "_render_status", None)
    started = Started()

    def start_render(name):
        started.append(presets.load_yaml(tmp_path / name)["scenes"])
        render._running = True
        return "Render started."

    def end(status="Render complete."):
        render._running, render._render_status = False, status
        restyle._advance()

    monkeypatch.setattr(render, "start_render", start_render)
    started.end = end
    return started


def add(images, prompt="an oil painting"):
    return restyle.add_jobs(images, prompt, 50, 512, "Fast", "Limited Palette")


def states():
    return [row[-1] for row in restyle.queue_rows()["data"]]


def test_jobs_render_one_after_another(queue, picture):
    assert add([picture(), picture(480, 640)], "first") == []
    add([picture()], "second")
    assert states() == ["waiting"] * 3
    restyle._advance()
    assert queue == ["first"] and states() == ["rendering", "waiting", "waiting"]
    restyle._advance()  # still rendering: nothing new starts
    assert queue == ["first"]
    queue.end()
    queue.end("Render ended (exit code 1).")
    assert queue == ["first", "first", "second"] and states() == ["done", "failed", "rendering"]
    assert "rendering 3 of 3" in restyle.queue_status()
    queue.end()
    assert states() == ["done", "failed", "done"] and restyle.queue_status() is None


def test_a_job_per_image_that_opens(queue, picture, tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("not an image")
    problems = add([picture(), str(notes), None])
    assert len(restyle._queue) == 1 and len(problems) == 2
    assert problems[0].startswith("notes.txt: Could not open") and problems[1].startswith("Your image: Drop in")
    assert restyle.queue_rows()["data"][0][1:6] == ["photo 640x480.png", "an oil painting", 50, 200, "Limited Palette"]


def test_stop_holds_the_queue(queue, picture, monkeypatch):
    add([picture(), picture()])
    restyle._advance()
    monkeypatch.setattr(render, "stop_render", lambda: queue.end("Render stopped.") or "Render stopped. Resume Render ...")
    assert restyle.stop() == "Render stopped. The queue is held with 1 waiting; press Run queue to continue."
    assert states() == ["stopped", "waiting"] and "held" in restyle.queue_status()
    restyle._advance()
    assert len(queue) == 1
    assert restyle.run_queue() == "Running the queue."
    restyle._advance()
    assert len(queue) == 2 and states() == ["stopped", "rendering"]


def test_the_queue_waits_for_a_render_started_with_go(queue, picture):
    assert restyle.start(picture(), "go", 50, 512, "Fast", "Limited Palette") == "Render started."
    add([picture()], "queued")
    restyle._advance()
    assert queue == ["go"] and states() == ["waiting"]
    queue.end()
    assert queue == ["go", "queued"]
    assert "Add to queue" in restyle.start(picture(), "go again", 50, 512, "Fast", "Limited Palette")


def test_clear_keeps_the_render_in_progress(queue, picture):
    add([picture(), picture()])
    restyle._advance()
    assert "keeps going" in restyle.clear_queue()
    assert states() == ["rendering"]
    queue.end()
    restyle.clear_queue()
    assert states() == [] and "empty" in restyle.run_queue()
