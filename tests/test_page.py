"""
The page app/ui.py builds: what is above the tabs, what the Run tab starts with, and what keeps
the frames and finish time above Start Render up to date.
"""
from types import SimpleNamespace

import gradio as gr
import pytest

import estimate
import presets
import render
import ui


@pytest.fixture(scope="module")
def page():
    """The page's blocks, its callbacks in the order they were added, the same by name, and the settings' fields."""
    demo = ui.make_ui()
    fns = list(demo.fns.values())
    by_name = {fn.name: fn for fn in fns}
    return SimpleNamespace(id=demo._id, blocks=demo.blocks, fns=fns, by_name=by_name,
                           fields=dict(zip(presets.CONF_FIELDS, by_name["load_existing"].outputs)))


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
    for name in ("show_early_save", "show_low_fps", "show_estimate"):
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


def test_the_finish_time_follows_what_it_depends_on(page):
    """The settings estimate.py lists, the number of scenes once they are typed, the queue and
    the render, and the clock. Loading a preset changes some settings after others, so it is
    worked out once more after that."""
    updates = [fn for fn in page.fns if fn.name == "show_estimate"]
    assert all(fn.inputs == list(page.fields.values()) for fn in updates)
    assert {page.fns[fn.trigger_after].name for fn in updates if fn.trigger_after is not None} == {"load_existing", "<lambda>"}
    (follows,) = [fn for fn in updates if fn.trigger_after is None]
    queue_shown = page.by_name["show_queue"].outputs[-1]
    (clock,) = [block for block in page.blocks.values() if isinstance(block, gr.Timer) and block.active]
    assert sorted(follows.targets) == sorted(
        [(page.fields[key]._id, "change") for key in estimate.FIELDS]
        + [(page.fields["scenes"]._id, "blur"), (queue_shown._id, "change"), (clock._id, "tick")])


def test_the_finish_time_reads_the_page(page, monkeypatch):
    monkeypatch.setattr(estimate, "estimate", lambda conf: conf)
    assert page.by_name["show_estimate"].fn(*range(len(presets.CONF_FIELDS))) == dict(zip(presets.CONF_FIELDS, range(len(presets.CONF_FIELDS))))


def test_encode_video_gets_the_warm_up_option(page):
    option = page.by_name["encode_video"].inputs[3]
    assert option.label == "Leave Out Warm-up Frames" and option.value is False
