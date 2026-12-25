"""
The page app/ui.py builds: what is above the tabs, what the Run tab starts with, and what an
opened page shows.
"""
from types import SimpleNamespace

import gradio as gr
import pytest

import render
import ui


@pytest.fixture(scope="module")
def page():
    """The page's blocks, its callbacks in the order they were added, and the same by name."""
    demo = ui.make_ui()
    fns = list(demo.fns.values())
    by_name = {fn.name: fn for fn in fns}
    return SimpleNamespace(id=demo._id, blocks=demo.blocks, fns=fns, by_name=by_name)


def tab_of(block):
    """The name of the tab a block is on; None above the tabs."""
    while block is not None and not isinstance(block, gr.Tab):
        block = block.parent
    return block.label if block else None


def test_every_tab_has_the_preset_the_buttons_and_the_progress(page):
    """Each of them once, above the tabs."""
    tabs = {}
    for block in page.blocks.values():
        text = block.value if isinstance(block, gr.Button) else getattr(block, "label", None)
        tabs.setdefault(text, []).append(tab_of(block))
    for text in ("Config Name", "Load Config", "Load", "Save", "Start Render", "Add to Queue", "Resume Render", "Stop Render",
                 "Status", "Progress"):
        assert tabs[text] == [None], text
    for name in ("show_early_save", "show_low_fps"):
        assert [tab_of(block) for block in page.by_name[name].outputs] == [None] * len(page.by_name[name].outputs), name


def test_the_run_tab_starts_with_the_latest_frame(page):
    run = next(block for block in page.blocks.values() if isinstance(block, gr.Tab) and block.label == "Run")
    assert isinstance(run.children[0], gr.Image) and run.children[0].label == "Latest Frame"
    assert run.children[0] in page.by_name["tick"].outputs


@pytest.mark.parametrize("running", [True, False])
def test_an_opened_page_shows_the_render(page, monkeypatch, running):
    """Also after a reload, and it follows a render that is going."""
    (load,) = [fn for fn in page.fns if fn.name == "refresh" and fn.targets == [(page.id, "load")]]
    assert [block.label for block in load.outputs[:3]] == ["Log", "Latest Frame", "Progress"]
    for name, value in {"_running": running, "_render_its": 0.0, "_log_lines": ["Preset: sunset"], "_render_dir": None}.items():
        monkeypatch.setattr(render, name, value)
    log, frame, progress, timer = load.fn("no such run")
    assert (log, frame, progress, timer.active) == ("Preset: sunset", None, "Starting..." if running else "", running)
