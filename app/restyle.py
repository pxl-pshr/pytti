"""
PyTTI Restyle
=============
Run via launch_restyle.bat — do not run directly with system Python.

A one-screen page that reworks a single image toward a text prompt. It renders the way the
full UI (ui.py) does, into the same outputs/ folder, so the full UI's Output tab lists its
runs too.
"""
import os
import sys
import threading
import time
from pathlib import Path

# The embedded Python doesn't add this file's folder to sys.path
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import ui  # noqa: E402  gradio's fixes, the theme and the one-window lock, before gradio is used

import gradio as gr  # noqa: E402
from PIL import Image  # noqa: E402

import paths  # noqa: E402
import presets  # noqa: E402
import render  # noqa: E402
import runs  # noqa: E402

# The hidden preset each restyle renders from; Load Config leaves out names starting with _
PRESET = "_restyle"
NAMESPACE = "restyle"
# Steps for each Quality choice. A frame is saved every SAVE_EVERY steps for the preview,
# and the last one is the result.
QUALITY = {"Fast": 200, "Balanced": 400, "Best": 800}
SAVE_EVERY = 50
STYLES = ["Limited Palette", "Unlimited Palette", "VQGAN"]
CLIP_LABELS = {
    "ViTB32": "ViT-B/32", "ViTB16": "ViT-B/16", "ViTL14": "ViT-L/14", "ViTL14_336px": "ViT-L/14@336px",
    "RN50": "RN50", "RN101": "RN101", "RN50x4": "RN50x4", "RN50x16": "RN50x16", "RN50x64": "RN50x64",
}
# direct_init_weight at "How much to change it" 0, falling along a cubic to 0 at 100: in test
# renders 80 kept the composition and only repainted it, 20 kept it with new detail painted
# in, 5 kept little and 0 none
KEEP_WEIGHT = 100.0
# Names the checks in presets.py use for the settings this page has
LABELS = {key: key.replace("_", " ").capitalize() for key in presets.CONF_FIELDS} | {
    "scenes": "Prompt", "init_image": "Image", "width": "Size", "height": "Size", "steps_per_scene": "Steps",
    "image_model": "Style", "cutouts": "Cutouts", "gradient_accumulation_steps": "Gradient Accumulation Steps",
}


def keep_weight(change) -> str:
    """direct_init_weight for "How much to change it" (0 to 100): how strongly the render is
    pulled back toward the original's pixels; blank, which turns that pull off, at 100."""
    weight = KEEP_WEIGHT * (1 - min(100, max(0, float(change))) / 100) ** 3
    return f"{weight:.1f}".rstrip("0").rstrip(".") if weight >= 0.05 else ""


def build_preset(image, prompt, change, size, quality, style,
                 seed="", steps=0, cutouts=None, clip_models=None, palette_size=None, palettes=None,
                 accumulation=None) -> tuple[dict | None, list[str]]:
    """The preset for one restyle and the problems that stop it, worded for the status box.

    Everything this page doesn't set comes from config/default.yaml; camera moves and the
    stabilization losses don't apply, so a still image changes only as the page says.
    """
    defaults = presets.load_defaults()
    problems = []
    if not image:
        problems.append("Drop in an image first.")
    prompt = " ".join(str(prompt or "").split())
    if not prompt:
        problems.append("Describe what to turn the image into, such as 'an oil painting with thick brush strokes'.")
    if problems:
        return None, problems
    try:
        with Image.open(image) as picture:
            width, height = picture.size
    except OSError:
        return None, [f"Could not open {Path(image).name} as an image."]
    size = int(size)
    steps = int(steps or 0) or QUALITY.get(quality, QUALITY["Balanced"])
    steps = -(-steps // SAVE_EVERY) * SAVE_EVERY  # whole saves, so the last step is saved
    chosen = clip_models if clip_models is not None else [key for key in presets.CLIP_MODELS if defaults.get(key)]
    preset = {
        **defaults,
        "scenes": prompt,
        "scene_prefix": "",
        "scene_suffix": "",
        "init_image": image,
        "direct_init_weight": keep_weight(change),
        "semantic_init_weight": "",
        "direct_image_prompts": "",
        "image_model": style,
        "animation_mode": "off",
        # The other side follows the image's shape
        "width": size if width >= height else -1,
        "height": -1 if width >= height else size,
        "steps_per_scene": steps,
        "steps_per_frame": SAVE_EVERY,
        "save_every": SAVE_EVERY,
        "interpolation_steps": 0,
        "pre_animation_steps": 0,
        "direct_stabilization_weight": "",
        "semantic_stabilization_weight": "",
        "depth_stabilization_weight": "",
        "edge_stabilization_weight": "",
        "flow_stabilization_weight": "",
        "breath_mode": False,
        "input_audio": "",
        "file_namespace": NAMESPACE,
        "seed": presets._seed_value(seed),
        **{key: key in chosen for key in presets.CLIP_MODELS},
    }
    for key, value in (("cutouts", cutouts), ("palette_size", palette_size), ("palettes", palettes),
                       ("gradient_accumulation_steps", accumulation)):
        if value is not None:
            preset[key] = int(value)
    preset = {key: preset[key] for key in presets.CONF_FIELDS}
    # The checks read settings as the full UI's fields show them: a blank Learning Rate and Seed
    values = {**preset, "learning_rate": "" if preset["learning_rate"] is None else preset["learning_rate"],
              "seed": "" if preset["seed"] == presets.RANDOM_SEED else preset["seed"]}
    problems = (presets.conf_problems(NAMESPACE, values, LABELS) + presets.missing_files(values, LABELS)
                + presets.preset_risks(values, {}, LABELS)[0] + presets.long_prompts(values, LABELS))
    return (None if problems else preset), problems


def _render(preset: dict) -> str:
    """Save the preset and start its render; call with _start_lock held. What to show in the status box.

    pytti reads config/conf/_restyle.yaml after the render starts, so it isn't saved while
    a render is running.
    """
    if render._running:
        return "Already rendering. Stop it first, wait for it to finish, or press Add to queue."
    try:
        presets.save_yaml(paths.CONF_DIR / f"{PRESET}.yaml", preset, header="# @package _global_\n")
    except OSError as e:
        return f"Could not save config/conf/{PRESET}.yaml: {e.strerror or e}."
    return render.start_render(f"{PRESET}.yaml")


def start(*args) -> str:
    """Start a render of the page's settings; what to show in the status box."""
    preset, problems = build_preset(*args)
    if preset is None:
        return " ".join(problems)
    with _start_lock:
        return _render(preset)


# ---------------------------------------------------------------------------
# Queue: jobs that render one after another, started by a thread so the queue keeps going
# with the page closed
# ---------------------------------------------------------------------------
_start_lock = threading.Lock()  # serializes saving _restyle.yaml and starting its render
_queue: list[dict] = []         # jobs in the order added: preset, a row for the table, state
_current: dict | None = None    # the job rendering now
_paused = False                 # Stop holds the queue until Run queue or Add to queue
_worker: threading.Thread | None = None
QUEUE_HEADERS = ["#", "Image", "Prompt", "Change", "Steps", "Style", "State"]

# Clicking the result opens it as large as the window allows; a click or Esc closes it.
# Listening on the document, as Gradio replaces the img each time the result changes.
ZOOM_HEAD = """
<style>
#result img { cursor: zoom-in; }
#zoom { position: fixed; inset: 0; z-index: 1000; display: flex; align-items: center; justify-content: center;
        background: rgba(0, 0, 0, 0.9); cursor: zoom-out; }
#zoom img { max-width: 95vw; max-height: 95vh; object-fit: contain; box-shadow: 0 0 24px #00e5ff55; }
</style>
<script>
document.addEventListener("click", (e) => {
    const img = e.target.closest("#result img");
    if (img) {
        const zoom = document.createElement("div");
        zoom.id = "zoom";
        zoom.innerHTML = "<img>";
        zoom.firstChild.src = img.src;
        zoom.addEventListener("click", () => zoom.remove());
        document.body.appendChild(zoom);
    }
});
document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") document.getElementById("zoom")?.remove();
});
</script>
"""


def add_jobs(images, *settings) -> list[str]:
    """Queue one job per image, all with the page's settings; the problems that kept any
    image out, each led by its file name."""
    global _paused
    problems = []
    for image in images:
        preset, why = build_preset(image, *settings)
        if preset is None:
            problems.append(f"{Path(image).name if image else 'Your image'}: {' '.join(why)}")
            continue
        with _start_lock:
            _queue.append({"preset": preset, "state": "waiting", "row": [
                Path(image).name, preset["scenes"], settings[1], preset["steps_per_scene"], preset["image_model"]]})
            _paused = False
    _start_worker()
    return problems


def _advance():
    """Record how the job that was rendering ended, and start the next one unless the queue
    is held or something else is rendering."""
    global _current
    with _start_lock:
        if render._running:
            return
        if _current is not None:
            status = render._render_status or ""
            _current["state"] = ("done" if status == "Render complete." else
                                 "stopped" if status.startswith("Render stopped") else "failed")
            _current = None
        while not _paused:
            job = next((job for job in _queue if job["state"] == "waiting"), None)
            if job is None:
                return
            message = _render(job["preset"])
            if render._running:
                job["state"], _current = "rendering", job
                return
            job["state"] = "failed"  # couldn't start; on to the next
            render._render_status = message


def _work():
    while True:
        try:
            _advance()
        except Exception as e:  # keep the queue going
            print(f"Restyle queue: {e!r}")
        time.sleep(1)


def _start_worker():
    global _worker
    if _worker is None:
        _worker = threading.Thread(target=_work, daemon=True)
        _worker.start()


def waiting() -> int:
    return sum(job["state"] == "waiting" for job in _queue)


def queue_rows() -> dict:
    """The queue table's value."""
    return {"headers": QUEUE_HEADERS, "data": [[n, *job["row"], job["state"]] for n, job in enumerate(_queue, 1)]}


def queue_status() -> str | None:
    """What the queue is doing, for the status box; None when it has nothing to say."""
    if _current is not None:
        n = _queue.index(_current) + 1
        return f"Queue: rendering {n} of {len(_queue)} ({_current['row'][0]}), {waiting()} waiting."
    if _paused and waiting():
        return f"Queue held with {waiting()} waiting; press Run queue to continue."
    return None


def run_queue() -> str:
    global _paused
    _paused = False
    if not waiting():
        return "The queue is empty. Set up a restyle and press Add to queue."
    _start_worker()
    return "Running the queue." if not render._running else "The queue runs once this render ends."


def clear_queue() -> str:
    """Drop every job except the one rendering."""
    with _start_lock:
        _queue[:] = [job for job in _queue if job is _current]
    return "Queue cleared." if not _current else "Queue cleared; the render in progress keeps going."


def stop() -> str:
    """Stop the render and hold the queue."""
    global _paused
    with _start_lock:
        _paused = True
    message = render.stop_render().split(" Resume Render")[0]
    return message + (f" The queue is held with {waiting()} waiting; press Run queue to continue." if waiting() else "")


def make_ui():
    defaults = presets.load_defaults()
    gr.set_static_paths([str(paths.OUTPUTS_DIR)])
    with gr.Blocks(title="PyTTI Restyle", theme=ui._THEME, css=ui._THEME_CSS, head=ZOOM_HEAD) as demo:
        gr.HTML("""
        <div style="display:flex; align-items:baseline; padding:12px 0 4px; border-bottom:1px solid #0d3048; margin-bottom:16px;">
            <span style="font-size:1.6rem; color:#00e5ff; letter-spacing:0.2em; text-transform:uppercase;">PyTTI</span>
            <span style="font-size:0.9rem; color:#ff6d00; letter-spacing:0.15em; margin-left:12px; text-transform:uppercase;">Restyle</span>
            <span style="font-size:0.7rem; color:#5fa8be; letter-spacing:0.1em; margin-left:16px;">Drop in an image, describe what it should become, press Go.</span>
        </div>
        """)
        with gr.Row(equal_height=True):
            image = gr.Image(label="Your image", type="filepath", sources=["upload", "clipboard"], height=420)
            result = gr.Image(label="Result (click to enlarge)", type="filepath", interactive=False, height=420,
                              elem_id="result")
        prompt = gr.Textbox(label="Prompt", lines=2, placeholder="an oil painting with thick brush strokes",
                            info="What the image should become. Short phrases work best; separate several with |.")
        with gr.Row():
            change = gr.Slider(0, 100, value=40, step=5, label="How much to change it",
                               info="0 stays close to your image; 100 lets the prompt take over.")
            size = gr.Slider(256, 1024, value=512, step=64, label="Size",
                             info="Pixels along the longer side; the other side follows your image's shape.")
        with gr.Row():
            quality = gr.Radio(list(QUALITY), value="Balanced", label="Quality",
                               info=" / ".join(f"{name}: {steps} steps" for name, steps in QUALITY.items()))
            style = gr.Radio(STYLES, value="Limited Palette", label="Style",
                             info="Limited Palette: painterly. Unlimited Palette: photographic. VQGAN: classic neural look.")
        with gr.Row():
            go = gr.Button("Go", variant="primary", scale=2)
            add = gr.Button("Add to queue", variant="primary", scale=1)
            stop_button = gr.Button("Stop", variant="stop", scale=1)
            again = gr.Button("Restyle the result", variant="secondary", scale=1)
            folder = gr.Button("Open output folder", variant="secondary", scale=1)
        status = gr.Textbox(label="Status", interactive=False, lines=2)
        progress = gr.Textbox(label="Progress", interactive=False, lines=1)
        with gr.Accordion("Queue", open=False):
            more = gr.File(label="Several images (optional)", file_count="multiple", file_types=["image"],
                           type="filepath", height=120)
            gr.Markdown("Add to queue makes one job from the page as it is, or one per image here when there are any. "
                        "Jobs render one after another, also with this page closed; change the settings and add more any time.")
            with gr.Row():
                run = gr.Button("Run queue", variant="secondary")
                clear = gr.Button("Clear queue", variant="secondary")
            table = gr.Dataframe(headers=QUEUE_HEADERS, value=queue_rows(), interactive=False, wrap=True)
        with gr.Accordion("Advanced", open=False):
            with gr.Row():
                seed = gr.Textbox(label="Seed (blank = random)", info="Enter the seed from a result's log to repeat it.")
                steps = gr.Number(label="Steps", value=0, precision=0, info="0 uses the Quality setting.")
                cutouts = gr.Number(label="Cutouts", value=defaults.get("cutouts"), precision=0, info=ui.TIPS["cutouts"])
                accumulation = gr.Number(label="Gradient Accumulation Steps", value=defaults.get("gradient_accumulation_steps"),
                                         precision=0, info=ui.TIPS["gradient_accumulation_steps"])
            clip_models = gr.CheckboxGroup(
                [(label, key) for key, label in CLIP_LABELS.items()], label="CLIP models",
                value=[key for key in presets.CLIP_MODELS if defaults.get(key)],
                info="Each adds detail and takes more GPU memory and time; the first use of each downloads it.")
            with gr.Row():
                palette_size = gr.Number(label="Palette Size", value=defaults.get("palette_size"), precision=0, info=ui.TIPS["palette_size"])
                palettes = gr.Number(label="Palettes", value=defaults.get("palettes"), precision=0, info=ui.TIPS["palettes"])
        with gr.Accordion("Log", open=False):
            log = gr.Textbox(label="Log", lines=14, max_lines=14, interactive=False, elem_id="log-box")
        timer = gr.Timer(value=2, active=False)

        settings = [prompt, change, size, quality, style, seed, steps, cutouts, clip_models,
                    palette_size, palettes, accumulation]
        inputs = [image, *settings]

        def busy() -> bool:
            """Whether the page needs live updates: a render, or a queue about to start one."""
            return render._running or (bool(waiting()) and not _paused)

        def go_clicked(*args):
            message = start(*args)
            return message, gr.Timer(active=busy())

        def add_clicked(image, files, *settings):
            images = [str(f) for f in files] if files else [image]
            problems = add_jobs(images, *settings)
            added = len(images) - len(problems)
            message = " ".join([f"Added {added} to the queue." if added else "Nothing added.", *problems])
            return message, queue_rows(), gr.Timer(active=busy())

        def tick():
            running = render._running
            frame = runs.get_latest_frame(NAMESPACE) if render._render_dir is not None else None
            queue = queue_status()
            if running:
                return (render._get_eta() or "Starting: loading models...", frame or gr.skip(), render.get_log(),
                        queue or gr.skip(), queue_rows(), gr.Timer(active=True))
            return ("", frame or gr.skip(), render.get_log(), queue or render._render_status or gr.skip(),
                    queue_rows(), gr.Timer(active=busy()))

        def stop_clicked():
            return stop(), queue_rows(), gr.Timer(active=False)

        def run_clicked():
            return run_queue(), gr.Timer(active=busy())

        def clear_clicked():
            return clear_queue(), queue_rows()

        def restyle_result(current):
            return current if current else gr.skip()

        def open_folder():
            run_dir = render._render_dir or runs._newest_run()
            folder_path = run_dir / "images_out" / NAMESPACE if run_dir else None
            if folder_path is None or not folder_path.is_dir():
                return "There is no result yet."
            os.startfile(folder_path)  # Windows only, as PyTTI Portable is
            return f"Opened {folder_path}."

        go.click(fn=go_clicked, inputs=inputs, outputs=[status, timer])
        add.click(fn=add_clicked, inputs=[image, more, *settings], outputs=[status, table, timer])
        timer.tick(fn=tick, outputs=[progress, result, log, status, table, timer])
        stop_button.click(fn=stop_clicked, outputs=[status, table, timer])
        run.click(fn=run_clicked, outputs=[status, timer])
        clear.click(fn=clear_clicked, outputs=[status, table])
        again.click(fn=restyle_result, inputs=[result], outputs=[image])
        folder.click(fn=open_folder, outputs=[status])
        # A page reload resets the timer and table; resume live updates if a render is still going
        demo.load(fn=lambda: (gr.Timer(active=busy()), queue_rows()), outputs=[timer, table])
    return demo


if __name__ == "__main__":
    if not ui._claim_single_instance():
        print("PyTTI is already running in another window. Close it to start PyTTI Restyle.")
        sys.exit(0)
    print(f"Using Python: {paths.PYTHON_EXE}")
    make_ui().launch(inbrowser=True, show_api=False, server_name="127.0.0.1", share=False)
