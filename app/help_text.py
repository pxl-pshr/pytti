"""
The settings help: the tip under each field, and the FAQ tab's settings reference.
"""
import html


# ---------------------------------------------------------------------------
# Tooltips
# ---------------------------------------------------------------------------
TIPS = {
    "scenes": "Text prompts the render works toward. Prompts separated by | are combined within a scene; use || to start a new scene.",
    "scene_prefix": "Added before every scene. Useful for style keywords that all scenes share.",
    "scene_suffix": "Added after every scene. Useful for quality keywords and negative prompts that all scenes share.",
    "direct_image_prompts": "Path or URL of an image the render is pulled toward pixel by pixel (no CLIP). Add :weight, and _maskpath for a mask.",
    "init_image": "Starting image for the render. Blank = start from noise.",
    "direct_init_weight": "How closely the render keeps to the init image's pixels at the start.",
    "semantic_init_weight": "How closely the render keeps to what the init image shows, as CLIP sees it, at the start.",
    "image_model": "Limited Palette: fast, painterly. Unlimited Palette: photographic. VQGAN: the classic VQGAN+CLIP look.",
    "vqgan_model": "Which VQGAN model to use when Image Model is VQGAN. Each downloads once, on first use: 0.3 to 4.3 GB (see the FAQ tab).",
    "animation_mode": "off: single image. 2D/3D: the camera moves each frame. Video Source: follows a video.",
    "video_path": "Source video for Video Source animation mode.",
    "frame_stride": "Source video frames to advance per animation frame. 1 = every frame, if FPS is the clip's own rate.",
    "width": "Output image width in pixels.",
    "height": "Output image height in pixels.",
    "translate_x": "Horizontal camera movement per frame. Supports Python expressions with t (time in seconds).",
    "translate_y": "Vertical camera movement per frame. Supports Python expressions with t (time in seconds).",
    "translate_z_3d": "Forward/back camera movement per frame (3D mode). Supports Python expressions with t (time in seconds).",
    "rotate_2d": "Rotation in degrees per frame (2D mode). Supports Python expressions with t (time in seconds).",
    "rotate_3d": "Quaternion [w, x, y, z] rotation per frame (3D mode). Supports Python expressions with t (time in seconds).",
    "zoom_x_2d": "Horizontal zoom per frame (2D mode). Supports Python expressions with t (time in seconds).",
    "zoom_y_2d": "Vertical zoom per frame (2D mode). Supports Python expressions with t (time in seconds).",
    "lock_camera": "3D only: cancels the average movement every frame, so Translate X/Y and turning leave only parallax. Turn off to pan or turn; rolls and Translate Z are not affected.",
    "field_of_view": "Camera field of view in degrees (3D mode), between 0 and 180. Lower = telephoto, higher = wide-angle.",
    "near_plane": "3D only: the depth model's 0-10 m range is spread from Near Plane to Far Plane, in pixels. Higher values push the scene farther away and weaken all movement; nothing is clipped.",
    "far_plane": "3D only: where the depth model's 10 m lands, in pixels (see Near Plane). Higher values push distant scenery farther away; nothing is clipped.",
    "border_mode": "How CLIP cutouts treat the area past the image edge (camera moves use Infill Mode). clamp keeps cutouts inside the image, wrap tiles, mirror reflects, black pads with black, smear repeats edge pixels.",
    "sampling_mode": "How the image is resampled when the camera or clip moves it. bicubic is sharpest.",
    "infill_mode": "How to fill areas revealed by camera movement.",
    "steps_per_scene": "Total steps for the whole scene. More = longer render, more developed image.",
    "steps_per_frame": "Steps before moving on to the next animation frame.",
    "interpolation_steps": "Steps over which one scene fades into the next.",
    "pre_animation_steps": "Steps run before any camera movement starts. Lets the image develop first. Best a multiple of Steps per Frame.",
    "cutouts": "How many random crops of the image CLIP looks at in each step. More = better guidance, slower.",
    "cut_pow": "How large the cutouts are. Higher = more small ones (fine detail), lower = more large ones (composition).",
    "learning_rate": "How much each step changes the image. Leave blank for auto (0.02 for the palette models, about 0.1 for VQGAN). Lower = more stable but slower.",
    "seed": "The same seed and settings give a similar render. Leave blank for a new random seed each run; the seed used is shown in the log.",
    "gradient_accumulation_steps": "Split each step's cutouts into N smaller batches, for the same result with less VRAM (default settings: about 14 GB at 1, 8 GB at 2, 5 GB at 5). 2 was fastest in tests. Must divide Cutouts evenly.",
    "palette_size": "Number of colors per palette swatch (Limited Palette mode).",
    "palettes": "Number of palette swatches (Limited Palette mode).",
    "gamma": "Gamma correction applied to the palette (Limited Palette mode).",
    "hdr_weight": "How strongly the palette is held to a full range from dark to bright, along the curve Gamma sets. 0 = off (Limited Palette mode).",
    "palette_normalization_weight": "Keeps the palettes different from each other and all in use (Limited Palette mode).",
    "random_initial_palette": "Start the palette from random colors instead of grayscale.",
    "lock_palette": "Keeps the palette's colors from changing during the render.",
    "target_palette": "Path to an image the palette is taken from. The render keeps to its colors, in Video Source mode only with Keep Target Palette on.",
    "keep_target_palette": "Video Source mode. On: the render keeps the target palette's colors throughout. Off: only the start has them, and the colors then change to the clip's own within a few frames.",
    "direct_stabilization_weight": "Keeps the pixels from changing much between frames, for a steadier image. In Video Source mode it holds them to the clip.",
    "semantic_stabilization_weight": "Keeps what the image shows, as CLIP sees it, from changing between frames.",
    "depth_stabilization_weight": "Keeps the depth of the scene from changing between frames.",
    "edge_stabilization_weight": "Keeps outlines from changing between frames.",
    "flow_stabilization_weight": "Keeps the motion between frames in line with the camera (3D) or the clip (Video Source), against flicker.",
    "flow_long_term_samples": "How many earlier frames, besides the last one, Flow Stabilization looks at (Video Source mode).",
    "input_audio": "Path to an audio file for audioreactive animation. Only used when input_audio_filters are defined in the preset YAML.",
    "file_namespace": "Name for the frame files. Each render is saved to outputs/<date>/<time>/images_out/<namespace>/ inside the app folder.",
    "frames_per_second": "Frame rate of the finished video. A Video Source clip is converted to it first, so an FPS below the clip's own rate skips some of its frames.",
    "save_every": "Save a frame every N steps. 0 = the same as Steps per Frame (recommended).",
    "skip_warm_up": "Starts the video where the motion starts. Leaves out the still frames saved during Pre-animation Steps, except the last.",
    "breath_mode": "Crossfades from the init image to the render: frame 1 is your image, the last frame is all render. Needs an init image; best with little camera motion.",
    "display_every": "No visible effect in this UI: pytti uses it for debug messages, which the log leaves out. The Latest Frame preview updates whenever a frame is saved.",
}

# ---------------------------------------------------------------------------
# The FAQ tab: the settings in groups, with longer descriptions
# ---------------------------------------------------------------------------
HELP_SECTIONS = [
    ("Prompts", [
        ("scenes", "Text prompts that describe what the image should look like. Separate prompts within a scene with <code>|</code> and weight them with <code>:weight</code> (e.g. <code>forest:2</code> for double weight). Use <code>||</code> to start a new scene; the old one fades into it over <code>interpolation_steps</code>. Negative weights push the image <em>away</em> from something. A third value, <code>:stop</code>, ends a prompt's push once it has done enough, and a negative weight should always have one (e.g. <code>blurry:-1:-.95</code>).", "string"),
        ("scene_prefix", "Text added before every scene. Useful for style keywords like <code>oil painting |</code> or <code>highly detailed |</code> that all scenes share.", "string"),
        ("scene_suffix", "Text added after every scene. Often used for negative prompts like <code>| text:-1:-.95 | watermark:-1:-.95</code>, which keep unwanted things out of all scenes.", "string"),
        ("direct_image_prompts", "Path or URL of an image the render is pulled toward directly, without CLIP: its pixels' colors are compared (with VQGAN, the model's own encoding of the image). Local paths such as <code>C:\\images\\ref.png</code> work; relative paths are looked up from the pytti folder. Separate several images with <code>|</code>. Supports <code>weight_mask</code> syntax with an absolute mask path, e.g. <code>C:\\images\\ref.png:1.5_C:\\masks\\mask.png</code>; a relative mask path is not found. Video masks must end in <code>.mp4</code>.", "path"),
        ("init_image", "Path to a starting image. The render begins from this instead of from noise, so it sets the first layout and focal point. Leave blank to start from noise. The two weights below keep the start close to it. To keep a whole animation close to an image, use the image as a prompt in <code>scenes</code>: <code>[C:\\images\\ref.png]:1</code>.", "path"),
        ("direct_init_weight", "How closely the render keeps to the init image's pixels. Higher = closer. In an animation it stops when the camera or clip first moves.", "weight"),
        ("semantic_init_weight", "Uses the init image as a prompt with this weight: the render shows the same kind of thing without copying the pixels. In an animation it stops when the camera or clip first moves. Mask paths go in <code>[ ]</code> brackets.", "weight"),
    ]),
    ("Image Model", [
        ("image_model", "<strong>Limited Palette</strong>: fast, painterly look with a limited number of colors, <code>palette_size × palettes</code>. <strong>Unlimited Palette</strong>: any color in any pixel, more photographic. <strong>VQGAN</strong>: the classic VQGAN+CLIP look (set <code>pixel_size: 1</code> with it, or it can run out of VRAM).", "choice"),
        ("vqgan_model", "Which VQGAN model to use when <code>image_model</code> is VQGAN. Options: <code>imagenet</code>, <code>coco</code>, <code>wikiart</code>, <code>sflckr</code>, <code>openimages</code>. Each was trained on different pictures and has a style of its own. A model downloads once, on first use: <code>coco</code> 0.3 GB, <code>openimages</code> 0.4 GB, <code>imagenet</code> 1.0 GB, <code>wikiart</code> 1.0 GB, <code>sflckr</code> 4.3 GB.", "choice"),
    ]),
    ("Animation", [
        ("animation_mode", "<strong>off</strong>: single image, no animation. <strong>2D</strong>: pans, zooms and rotates the image each frame. <strong>3D</strong>: moves a camera through the image, using depth that AdaBins estimates from it. <strong>Video Source</strong>: renders on top of a video, following its motion with optical flow.", "choice"),
        ("translate_x", "Horizontal camera shift per frame (pixels). Accepts Python expressions using <code>t</code> (time in seconds, scaled by <code>frames_per_second</code>), e.g. <code>10*sin(t/30)</code>.", "expression"),
        ("translate_y", "Vertical camera shift per frame (pixels). Takes the same expressions; <code>t</code> is time in seconds.", "expression"),
        ("translate_z_3d", "Forward/backward camera movement per frame (3D mode only). Positive = move forward into the scene. Expressions with <code>t</code> supported. In 3D mode, motion expressions can also use the depth of the current frame in pixels: <code>r</code> (nearest point), <code>R</code> (farthest point) and <code>mu</code> (typical depth).", "expression"),
        ("rotate_3d", "Quaternion rotation per frame in 3D mode: <code>[w, x, y, z]</code>. Use <code>cos(radians(N))</code> and <code>sin(radians(N))</code> for smooth rotations. <code>t</code> is time in seconds; <code>r</code>, <code>R</code> and <code>mu</code> (see <code>translate_z_3d</code>) work here too.", "expression"),
        ("rotate_2d", "Rotation in degrees per frame (2D mode). Expressions with <code>t</code> (time in seconds) supported.", "expression"),
        ("zoom_x_2d", "Horizontal zoom per frame (2D mode). <code>0</code> = no zoom. Expressions with <code>t</code> supported.", "expression"),
        ("zoom_y_2d", "Vertical zoom per frame (2D mode). <code>0</code> = no zoom. Expressions with <code>t</code> supported.", "expression"),
        ("lock_camera", "3D mode only. Subtracts the average movement from every frame so the view doesn't drift. That cancels <code>translate_x</code>, <code>translate_y</code> and looking up, down, left or right, leaving only the parallax between near and far objects: turn it off to pan or turn. Rolls and <code>translate_z_3d</code> are not affected. It does nothing during <code>pre_animation_steps</code>, when the camera doesn't move yet.", "bool"),
        ("field_of_view", "Vertical FOV in degrees (3D mode), more than 0 and less than 180. Lower values (30–40) give a telephoto look; higher (80–100) give wide-angle distortion.", "number"),
        ("near_plane", "3D mode. The depth model measures 0 to 10 meters, and <code>near_plane</code> and <code>far_plane</code> spread that range over pixels: with the defaults (1 and 10000) something 1 meter away sits about 1000 pixels from the camera. 3D moves shrink with depth, so raising <code>near_plane</code> pushes everything farther away, which weakens all movement and flattens the parallax. Nothing is clipped.", "number"),
        ("far_plane", "3D mode. Where the depth model's 10 meters lands, in pixels (see <code>near_plane</code>). Higher values push distant scenery farther away, so camera moves shift it less. Nothing is clipped.", "number"),
        ("video_path", "Path to the source video, such as an MP4 or MOV file (Video Source mode). Each of its frames guides one animation frame, unless <code>frame_stride</code> skips some.", "path"),
        ("frame_stride", "Video frames to advance per output frame. <code>1</code> = use every frame, <code>2</code> = every other, counted after the clip is converted to <code>frames_per_second</code>. Only used in Video Source mode.", "number"),
    ]),
    ("Canvas & Edges", [
        ("width", "Output width in pixels. Larger = more detail but slower and more VRAM. Set to <code>-1</code> to derive it from the init image's (or source video's) aspect ratio. 3D mode and depth stabilization need a frame of at least about 384x384: <code>width × pixel_size ÷ 32</code> times <code>height × pixel_size ÷ 32</code>, each rounded down, must be at least 129, so 512x288 works and 512x256 does not.", "number"),
        ("height", "Output height in pixels. Same considerations as width, including the 3D minimum size. Set to <code>-1</code> to derive it from the init image's (or source video's) aspect ratio.", "number"),
        ("border_mode", "How CLIP's cutouts treat the area past the image edge; camera moves use <code>infill_mode</code> instead. <code>clamp</code> keeps cutouts inside the image, <code>wrap</code> tiles the image, <code>mirror</code> reflects it, <code>black</code> pads with black and <code>smear</code> repeats the edge pixels.", "choice"),
        ("sampling_mode", "How the image is resampled when the camera or clip moves it: <code>nearest</code> (hard pixels), <code>bilinear</code> (smooth), <code>bicubic</code> (smooth and sharper).", "choice"),
        ("infill_mode", "How to fill newly revealed areas after camera movement: <code>wrap</code>, <code>mirror</code>, <code>black</code>, or <code>smear</code>.", "choice"),
    ]),
    ("Steps & Timing", [
        ("steps_per_scene", "Total steps per scene. Frames generated = <code>steps_per_scene / steps_per_frame</code>. Keep it at least <code>interpolation_steps</code>, or the crossfade into the next scene never finishes. More steps = more refined image and more frames. In Video Source mode the render ends with the clip, however high this is.", "number"),
        ("steps_per_frame", "Steps for each animation frame. Lower = more frames from the same steps, but less refinement per frame.", "number"),
        ("interpolation_steps", "Steps over which one scene fades into the next (scenes are separated with <code>||</code>): the old scene's prompts get weaker while the new ones get stronger. <code>0</code> switches at once.", "number"),
        ("pre_animation_steps", "Steps to run before any camera movement begins. Lets the image develop from noise before motion starts. Keep it a multiple of <code>steps_per_frame</code> (see <code>save_every</code>). The frames saved meanwhile are stills; Leave Out Warm-up Frames, next to Encode Video, leaves them out of the video.", "number"),
    ]),
    ("CLIP & Refinement", [
        ("cutouts", "How many random crops of the image CLIP looks at in each step. More cutouts = better guidance and quality, but slower and with more VRAM. 40–60 is typical.", "number"),
        ("cut_pow", "How large the cutouts are. Higher (2–3) = more small ones, which bring out fine detail but can make the render unstable. Lower = more large ones, which bring out the overall composition.", "number"),
        ("cutout_border", "Pads the whole image by this fraction of its size so cutouts can reach past the edges, into padding filled as <code>border_mode</code> says. <code>0</code> = cutouts stay inside the image. With <code>clamp</code> cutouts always stay inside, and the padding only places more of them at the edges.", "number"),
        ("learning_rate", "How much each step changes the image. Leave blank to use the image model's own rate: 0.02 for Limited and Unlimited Palette, about 0.1 for VQGAN. For the palette models try 0.01–0.04; higher values change the image faster but can overshoot. Must be more than 0.", "number"),
        ("reset_lr_each_frame", "Each step carries on some of the change made by the steps before it. With this on, that starts over at every new frame. Turning it off can reduce color shifts between frames, but can make the render unstable.", "bool"),
        ("smoothing_weight", "Evens out differences between neighboring pixels. Higher = smoother, more painterly images. Lower = more detail and texture, but possibly noise.", "number"),
        ("seed", "The number the render's random choices start from. The same seed with the same settings gives a similar render, not an identical one. Leave blank for a new random seed each run; the seed each render used is printed at the top of its log, so you can enter it here to render it again.", "number"),
        ("gradient_accumulation_steps", "Splits each step's cutouts into N smaller batches; it does not change the result. Must divide <code>cutouts</code> evenly. Higher values use less GPU memory: with the default settings a render uses about 14 GB at 1, about 8 GB at 2 and about 5 GB at 5. In tests on an RTX 4090, 2 was the fastest, so go higher only if a render runs out of memory.", "number"),
        ("ViTB32", "Enable the ViT-B/32 CLIP model. Fast, good at composition, and a good one to start with. Every CLIP model you turn on takes a lot of VRAM. Downloads once, on first use: 338 MB.", "bool"),
        ("ViTB16", "Enable the ViT-B/16 CLIP model. Sees finer detail than B/32. Slightly slower. Downloads once, on first use: 335 MB.", "bool"),
        ("ViTL14", "Enable the ViT-L/14 CLIP model. High quality but significantly slower and uses more VRAM. Downloads once, on first use: 890 MB.", "bool"),
        ("ViTL14_336px", "ViT-L/14 at 336px input resolution. Highest quality CLIP model but very heavy on VRAM. Downloads once, on first use: 891 MB.", "bool"),
        ("RN50", "Enable the ResNet-50 CLIP model. Picks up texture and style differently from the ViT models, so it can add detail they miss. Downloads once, on first use: 244 MB.", "bool"),
        ("RN101", "Enable the ResNet-101 CLIP model. Similar to RN50 but slightly better quality. Downloads once, on first use: 278 MB.", "bool"),
        ("RN50x4", "Enable the ResNet-50x4 CLIP model. Good balance of quality and speed. Works well together with the ViT models. Downloads once, on first use: 402 MB.", "bool"),
        ("RN50x16", "Enable the ResNet-50x16 CLIP model. High quality but heavy on VRAM. Downloads once, on first use: 630 MB.", "bool"),
        ("RN50x64", "Enable the ResNet-50x64 CLIP model. Highest quality ResNet variant. Extremely heavy on VRAM, so only use it with plenty of GPU memory. Downloads once, on first use: 1.3 GB.", "bool"),
    ]),
    ("Limited Palette", [
        ("palette_size", "Number of colors per palette swatch. Total colors = <code>palette_size × palettes</code>. Lower (3–6) = more stylized/posterized. Higher (20–50) = smoother gradients.", "number"),
        ("palettes", "Number of independent palette swatches. More palettes = more color variety across the image. 12–30 is typical. Total colors = <code>palette_size × palettes</code>.", "number"),
        ("gamma", "Relative gamma value for the palette. Higher = darker with more contrast. Lower = brighter midtones.", "number"),
        ("hdr_weight", "How strongly the palette is held to a full range from dark to bright, along the curve <code>gamma</code> sets. <code>0</code> = off, 0.3–0.5 = subtle, 1.0+ = strong contrast.", "number"),
        ("palette_normalization_weight", "Keeps the palettes different from each other and all in use, so the image doesn't lose any of them.", "number"),
        ("random_initial_palette", "Start with random colors instead of grayscale. Without this, palettes start grayscale and pick up color during the render. Good for abstract work.", "bool"),
        ("lock_palette", "Freeze the palette so colors don't change during the render. Palettes start grayscale, so this tends to give a grayscale render unless <code>random_initial_palette</code> or <code>target_palette</code> is used.", "bool"),
        ("target_palette", "Path to an image the palette is taken from. The render keeps to those colors from start to finish. In Video Source mode with <code>reencode_each_frame</code> on, it does so only with <code>keep_target_palette</code> on.", "path"),
        ("keep_target_palette", "Only for Video Source mode with a <code>target_palette</code> and <code>reencode_each_frame</code> on. On: the colors stay those of the target palette. Off, the default: the palette is let go at the first clip move, so only the start has its colors. They then change to the clip's own within a few frames. With <code>lock_palette</code> on, the colors stay either way.", "bool"),
        ("pixel_size", "Output scale. Frames are saved at <code>(width × pixel_size) × (height × pixel_size)</code>. With Limited/Unlimited Palette the image is made at <code>width × height</code> and each of its pixels becomes a <code>pixel_size</code>-wide block (chunky pixel-art look); with VQGAN the whole image is rendered larger. Higher values use more VRAM.", "number"),
    ]),
    ("Stabilization", [
        ("direct_stabilization_weight", "Holds each frame to the one before it, moved along with the camera, pixel by pixel. In Video Source mode it holds each frame to the clip's own frame instead, and so do the next three settings. Higher = less flicker but more ghosting. <code>1</code> is a good default. Supports <code>weight_mask</code> syntax.", "weight"),
        ("semantic_stabilization_weight", "Keeps what the image shows, as CLIP sees it, from drifting between frames, while the pixels can still change. Supports masks.", "weight"),
        ("depth_stabilization_weight", "Keeps the depth of the scene from changing between frames. It uses the depth model of 3D mode, so it needs the same minimum frame size (see <code>width</code>). <strong>Makes renders much slower.</strong> Supports masks.", "weight"),
        ("edge_stabilization_weight", "Keeps outlines in place between frames, which reduces shimmer on hard edges. Costs little speed. Supports masks.", "weight"),
        ("flow_stabilization_weight", "Uses optical flow to reduce flicker in 3D and Video Source mode. In 3D it makes the picture move the way the camera did; in Video Source mode it holds each frame to the last rendered one, moved along with the clip. Slows 3D renders down a lot and Video Source renders a little.", "weight"),
        ("flow_long_term_samples", "Video Source mode only: how many earlier frames, besides the last one, <code>flow_stabilization_weight</code> looks at. They go back up to <code>2^N</code> frames. Higher = steadier over time but slower. These frames are reloaded from backups, so <code>backups</code> must be at least <code>2^N + 1</code> (raised automatically).", "number"),
        ("reencode_each_frame", "Video Source mode only. On: each new frame starts from the clip's own frame. Off: it starts from the last rendered frame, moved along with the clip; after a cut in the clip it starts from the clip's frame again.", "bool"),
    ]),
    ("Audio (Experimental)", [
        ("input_audio", "Path to a WAV/MP3 file for audioreactive animation. Each filter follows how loud one frequency band is, as a variable that weights and camera moves can use. The filters are not editable in this UI: add an <code>input_audio_filters</code> list to the preset YAML in <code>config/conf/</code>, otherwise the audio is ignored.", "path"),
        ("input_audio_offset", "How many seconds into the audio file the animation starts, to line the two up.", "number"),
    ]),
    ("Output", [
        ("file_namespace", "Name for the frame files and their folder. Each render gets its own timestamped folder, <code>app/outputs/&lt;date&gt;/&lt;time&gt;/images_out/&lt;namespace&gt;/</code>, so earlier renders are never overwritten.", "string"),
        ("frames_per_second", "Frame rate of the finished video. It also sets how fast <code>t</code> runs in expressions. 12–15 for dreamy, 24–30 for smooth. In Video Source mode the clip is converted to this rate before the render starts, so at <code>15</code> a 30 fps clip loses every other frame. To use all of them, set it to the clip's own rate; a warning above Start Render says when it is lower.", "number"),
        ("save_every", "Save a PNG frame every N steps. <strong>0 = the same as steps_per_frame</strong> (recommended). Keep <code>pre_animation_steps</code> a multiple of <code>steps_per_frame</code> so each frame is saved right before the camera moves, when it's most refined; a warning above Start Render says when it isn't.", "number"),
        ("display_every", "Has no visible effect in this UI: pytti uses it for debug messages, which the live log leaves out. The Latest Frame preview updates whenever a frame is saved (see <code>save_every</code>).", "number"),
        ("backups", "How many <code>.bak</code> backup files each run keeps in its <code>backup</code> folder, one for each of the latest saved frames. Resume Render continues a stopped or failed render from the newest one, so renders keep at least 2: a lower value is raised when the render starts, without changing the preset. Each takes about <code>(palettes + 1) × width × height × 4</code> bytes with Limited Palette, about 20 MB at 512x512, and much less with the other image models. Video Source mode also reloads earlier frames from these for optical flow and needs at least <code>2^flow_long_term_samples + 1</code>; lower values are raised automatically.", "number"),
        ("breath_mode", "Crossfades the saved frames from the <code>init_image</code> to the render: the first frame is almost all init image, the last one all render. Needs an <code>init_image</code>. Works with all animation modes, but looks best with little or no camera motion: the init image stays still while the camera moves.", "bool"),
    ]),
]

def _format_default(value) -> str | None:
    """Render a default.yaml value for the help tab; None for resolver strings like ${now:%f}."""
    if isinstance(value, str) and value.startswith("${"):
        return None
    if value is None or value == "":
        return "blank"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _build_help_html(defaults: dict):
    """The HTML of the FAQ tab, with defaults taken from default.yaml."""
    type_badges = {
        "string": ("STR", "#5fa8be"),
        "path": ("PATH", "#ff6d00"),
        "weight": ("WEIGHT", "#ff6d00"),
        "expression": ("EXPR", "#a855f7"),
        "number": ("NUM", "#39ff14"),
        "bool": ("BOOL", "#00e5ff"),
        "choice": ("CHOICE", "#00e5ff"),
    }
    rows = []
    for section, fields in HELP_SECTIONS:
        rows.append(f'<tr class="wiki-section" data-search="{section.lower()}"><td colspan="3" style="padding:14px 8px 6px; color:#00e5ff; font-size:0.85rem; letter-spacing:0.12em; text-transform:uppercase; border-bottom:1px solid #0d3048;">{section}</td></tr>')
        for name, desc, ftype in fields:
            badge_label, badge_color = type_badges.get(ftype, ("?", "#5fa8be"))
            shown_default = None
            if name in defaults and ftype not in ("string", "path"):
                shown_default = _format_default(defaults[name])
            if shown_default is not None:
                desc = f"{desc} Default: <code>{html.escape(shown_default)}</code>."
            rows.append(
                f'<tr class="wiki-row" data-search="{name.lower()} {section.lower()} {desc.lower()}">'
                f'<td style="padding:8px; color:#00e5ff; white-space:nowrap; vertical-align:top; width:1%; font-size:0.8rem;">{name}</td>'
                f'<td style="padding:8px 10px; vertical-align:top; width:1%;"><span style="background:{badge_color}22; color:{badge_color}; padding:1px 6px; border-radius:2px; font-size:0.65rem; letter-spacing:0.05em;">{badge_label}</span></td>'
                f'<td style="padding:8px; color:#5fa8be; font-size:0.78rem; line-height:1.5;">{desc}</td>'
                f'</tr>'
            )
    table = "\n".join(rows)
    return f"""
    <div id="wiki-container">
        <input type="text" id="wiki-search" placeholder="Search settings..."
               style="width:100%; padding:10px; margin-bottom:12px; background:#020a10; border:1px solid #0d3048;
                      color:#00e5ff; font-family:'Share Tech Mono',monospace; font-size:0.8rem; border-radius:2px;
                      outline:none;"
               onfocus="this.style.borderColor='#00e5ff'; this.style.boxShadow='0 0 8px rgba(0,229,255,0.2)';"
               onblur="this.style.borderColor='#0d3048'; this.style.boxShadow='none';"
               oninput="
                   let q = this.value.toLowerCase();
                   let rows = document.querySelectorAll('#wiki-table .wiki-row');
                   let sections = document.querySelectorAll('#wiki-table .wiki-section');
                   rows.forEach(r => r.style.display = (!q || r.dataset.search.includes(q)) ? '' : 'none');
                   sections.forEach(s => {{
                       let next = s.nextElementSibling;
                       let anyVisible = false;
                       while (next && !next.classList.contains('wiki-section')) {{
                           if (next.style.display !== 'none') anyVisible = true;
                           next = next.nextElementSibling;
                       }}
                       s.style.display = (!q || anyVisible) ? '' : 'none';
                   }});
               ">
        <table id="wiki-table" style="width:100%; border-collapse:collapse;">
            {table}
        </table>
    </div>
    """
