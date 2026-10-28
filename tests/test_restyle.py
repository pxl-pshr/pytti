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
    assert {"go_clicked", "tick", "stop_clicked", "restyle_result", "open_folder"} <= names
