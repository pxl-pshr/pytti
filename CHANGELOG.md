# Changelog

What changed in each version of PyTTI Portable, newest first.

## [Unreleased]

### Added

- Restyle, a one-screen page for a single image, started with `launch_restyle.bat`: drop in an image, describe what it should become, set how much to change it, the size, quality and style, and press Go. An Advanced section has the seed, steps, cutouts, CLIP models and palette. It renders with the same checks as the full UI, into `app\outputs`, where the full UI's Output tab lists its results.
- A queue for Restyle: Add to queue saves the page's image and settings as a job, or one job per image in the Queue section's "Several images" box. Jobs render one after another, also with the page closed, and the Queue table shows each one's image, prompt, settings and state. Stop holds the queue; Run queue continues it and Clear queue empties it.
- Clicking Restyle's result opens it as large as the window allows; a click or Esc closes it.

### Changed

- The UI no longer draws scanlines over the page, which also darkened every fourth pixel row of the image previews.
- The credits in README.md name more of the people, papers and projects pytti-core builds on.

## [1.2.0-beta] - 2026-12-25

### Added

- A render queue. Add to Queue saves the preset like Start Render and renders it, as it is at that moment, after the current render, so the prompt or any other setting can be changed and queued while a render runs. Renders in the queue start by themselves, also with the page closed. The Queue list on the Run tab names each one by the settings it changes and takes renders out again, and Finished renders shows which run folder each one went to. A render that fails stays in the list while the next one starts, and Start Queue continues it. Stop Render holds the queue, and a queue that isn't done when PyTTI closes is there again the next time, until Start Queue.
- Load Config starts with a (defaults) entry, which fills in the settings from `config/default.yaml` with a blank Config Name. A page reload brings back the preset last loaded or saved, as it is on disk, instead of resetting every field to the defaults.
- Resume Render continues a render that was stopped, failed or cut off by a restart from its newest backup, in its own run folder and with the settings it was started with. Its frames continue the run's numbering, so Encode Video makes one video of them, and its log is added to the run's `render.log`. After Stop Render or a failed render, the status box says from which frame it can continue. Resume This Run, on the Output tab, does the same for any earlier run.
- Above Start Render, the page shows how many frames and seconds of video the settings make, how long the render takes and when it would be done, also when it goes into the queue. The time comes from the log of the last render with the same size, models and cutouts. Without one, only the frames are shown.
- Leave Out Warm-up Frames, next to Encode Video, starts the video where the motion starts, without the still frames saved during Pre-animation Steps. The video gets a name of its own, such as `default_15fps_no_warmup.mp4`, so it doesn't replace the one with all of the frames.
- When a render starts, its log shows how many frames and seconds of video it will make, the models it downloads first and their sizes, and the disk space it needs next to what is free. The status box warns when the render is shorter than its Video Source clip or audio, giving the Steps per Scene that covers it, when the clip is stretched to another shape, when the audio runs out before the render ends or Audio Offset is past its end, when the disk is too full, and when Gradient Accumulation Steps is 1 on a GPU with less than 16 GB, since 2, the default, gives the same result with much less GPU memory.
- Start Render reports a scene prompt longer than the 77 tokens CLIP reads, naming it, before any model loads. Load and Save mention it too.
- The page warns, above Start Render, when frames would be saved before they have had all their steps, which happens when Pre-animation Steps isn't a multiple of Steps per Frame, and a button next to the warning fixes it. Until now only the status box mentioned it, after Save or Start Render, and not when Save Every N Steps was set to Steps per Frame.
- The page warns when FPS is lower than the frame rate of the Video Source clip, because some of the clip's frames are then skipped: at 15, a 30 fps clip loses every other one. A button next to the warning sets FPS to the clip's rate, and raises Steps per Scene if the render would then end before the clip does. Start Render mentions it too.
- The system check warns when Windows' Smart App Control is on or in evaluation mode, and `launch.bat` warns when it is on, since Windows can switch it on after the install. It blocks PyTorch's unsigned files, and renders then fail with "WinError 4551". When a render fails that way, the status box explains how to turn Smart App Control off, and README.md has a troubleshooting entry for it.
- Tests that need no GPU, in `tests/`, for the pytti-core and kornia patches, the settings checks behind Save and Start Render, Resume Render, the render queue, the summary a render starts with, which folder each model loads from, and the files PyTTI Portable downloads from its Hugging Face mirror. GitHub Actions runs them on every push and pull request, and checks the mirror weekly. README.md says how to run them.
- Keep Target Palette, below Target Palette, keeps the target palette's colors for a whole Video Source render. Off, the default, only the start has them, and the colors then change to the clip's own within a few frames, as in earlier versions. It has an effect with Re-encode Each Frame on and Lock Palette off, both defaults.

### Changed

- Load Config, Save, the render buttons, the status and the progress are above the tabs, so they are there on every tab instead of only on Run. The Run tab starts with the latest frame, above the queue and the log, and shows it at a size that fits the window. An opened or reloaded page shows the last frame and the log right away, without Refresh.
- Faster renders that need less GPU memory: speed patches for pytti-core and kornia. With the default settings, steps on an RTX 4090 are about twice as fast as in 1.1.0-beta, and a render needs about 8 GB of GPU memory instead of about 14 GB. Each step has less to compute and waits less on the CPU, and GPUs with more than 20 GB get a further speedup in CLIP. In Video Source mode, saving a frame no longer restarts ffmpeg, and long-term motion is tracked only when Flow Stabilization is on.
- The Gradient Accumulation Steps help text gives the memory used at 1, 2 and 5, and the README has troubleshooting entries for running out of GPU memory and for slow renders.
- Installing no longer needs Git. pytti-core, AdaBins, GMA, taming-transformers and CLIP install from wheels on PyTTI Portable's Hugging Face mirror, each checked against its SHA-256, instead of from their GitHub repositories. Git is only needed to install with `git clone` and update with `git pull`.
- `install.bat` installs every package at the version this release was tested with, listed in `app\constraints.txt`. That includes about 100 packages it doesn't name itself, which until now came in at whatever version was newest on the day of the install. pip is pinned too.
- Encode Video, Video Source mode and audio input use ffmpeg 7.1 instead of 4.2.2 from 2019 (imageio-ffmpeg 0.6.0). After updating, PyTTI replaces its copy, `python\ffmpeg.exe`, the next time it uses ffmpeg.
- Save and Start Render ask before replacing a preset the page didn't load or save, such as one whose name was typed in. Pressing again replaces it. Names that differ only in case count as the same preset, as they do in Windows.
- Start Render reports mistakes in weight, prompt and camera move expressions, such as an unclosed bracket or a misspelled name, before any model loads. Load and Save mention them too.
- `LICENSE` holds only the standard MIT text, so GitHub recognizes the license. The notice for the parts derived from pytti-core moved to `NOTICE`.
- Models download to the pytti folder's `cache\models` instead of `%USERPROFILE%\.cache`, and Video Source conversions go to `cache\video` instead of `%TEMP%\pytti-video-cache`, where copies no render has used for 30 days are deleted. Models that earlier versions downloaded to `%USERPROFILE%\.cache` are still used from there, so nothing is downloaded again; the README's [Disk space](README.md#disk-space) section says how to move them into the pytti folder.
- `install.bat` keeps pip's download cache and temporary files in the pytti folder, in `cache\pip` and `cache\tmp`, instead of `%LOCALAPPDATA%\pip\cache` and `%TEMP%`. Installing on another drive no longer also needs 8 GB free on the drive with the temp folder, usually C:; the system check asks for about 17 GB on the install drive only.
- The help for each CLIP model gives its download size.
- Updated the help texts, README.md and PROMPTING.md.
- Every render keeps at least 2 backups, for Resume Render: Backups defaults to 2, and a preset's lower value is raised when the render starts, without changing the preset. With Limited Palette each takes about 20 MB at 512x512.
- GitHub's Download ZIP leaves out what installing and running PyTTI Portable doesn't need: the tests, the GitHub Actions workflows and the README's example images (15 MB). `git clone` still includes them.
- `app\patch_gradio.py` is now `app\patch_pytti.py`: it patches pytti-core, AdaBins and kornia, not Gradio.
- `app\ui.py` is split into modules next to it: `presets.py`, `render.py`, `runs.py`, `help_text.py` and `paths.py`. `ui.py` still builds the page, and `launch.bat` still runs it.

### Fixed

- PyTTI opens behind a proxy set in Windows' settings that can't reach the PC itself, such as some company, school or VPN proxies. Launching stopped with "When localhost is not accessible, a shareable link must be created", or with a connection error. Model downloads still go through the proxy.
- CLIP's guidance lost small values to rounding, because the CLIP models run in 16 bits: ViT-B/16 steered the image less precisely, and ViT-L/14 hardly at all. The values are now scaled to fit. The same settings give a slightly different picture than before, a little closer to its prompts, with slightly more contrast and detail and slightly less color.
- Flow Stabilization and Video Source mode track motion more accurately. The motion model got pixel values from 0 to 1 instead of 0 to 255; on known movements its error is now 3 to 5 times smaller.
- The VQGAN Model help no longer says the wikiart download is unreliable, and gives each model's download size.
- An audio variable used on its own in a 2D camera move, such as `zoom_x_2d: 'fLo*20'`, stopped the render with "expected scalar type Float but found Double".
- Saving a preset in the first seconds after Start Render no longer changes the render that just started. pytti reads its settings some seconds after it starts, and until now it read them from the preset itself.
- A preset with `restore: true` stopped the render with an error, since a new render's folder has no backups to restore from. pytti now starts from the beginning with a warning; Resume Render continues a render instead.

### Security

- Presets are checked for settings that could run code on the PC, when loaded and before a render: a `hydra:` or `defaults:` section, `${...}` in a prompt, weight or camera move, and expressions that use more than numbers, arithmetic, `t`, math functions and audio variables, such as `np.` calls. Start Render refuses such a preset, and Save mentions the problem. A `models_parent_dir` other than the default gets a note, since VQGAN model files can run code too. README.md and PROMPTING.md say presets can run code and list what expressions may use.
- Pillow 10.4.0 replaces 9.4.0, whose WebP decoder had a heap overflow that a crafted image could exploit (CVE-2023-4863). pytti opens init images, image prompts, masks and target palettes with Pillow, including images it downloads from a URL.
- hydra-core 1.3.7 replaces 1.3.2. It refuses some dangerous targets in configs, but Hydra itself says that isn't complete protection.
- When the model mirror can't be reached, VQGAN files downloaded from their original sources are checked against the mirror's SHA-256 before PyTorch loads them, and coco downloads over HTTPS. A file that doesn't match is deleted with an error.
- Backups are loaded as plain data, when a render is resumed and when Video Source mode reloads earlier frames, so a backup file in a run folder can't run code.

## [1.1.0-beta] - 2026-10-04

### Added

- RTX 50xx support: PyTorch 2.7.1 with CUDA 12.8, which also rendered 20–30% faster than PyTorch 2.0 in tests on an RTX 4090. It needs NVIDIA driver 528.33 or newer (570.65 or newer recommended), which `install.bat` checks before it changes anything.
- A system check before installing or updating. `install.bat` checks Windows, the GPU and its driver, RAM, disk space, the install folder, Git and the Visual C++ runtime before it downloads anything, and says what to fix.
- Models download first from PyTTI Portable's mirror on Hugging Face, [pxlpshr/pytti-models](https://huggingface.co/pxlpshr/pytti-models), each checked against its SHA-256, with the original sources as fallback. The mirror has all nine CLIP models, the depth model and all five VQGAN models.
- [PROMPTING.md](PROMPTING.md), a reference for the prompt syntax and preset YAML.
- Each render's seed is shown at the top of its log, so the render can be run again with the same seed. The result is similar, not identical.
- Settings are checked before a preset is saved or a render starts, among them empty fields, the seed, the learning rate, config and File Namespace names, that a CLIP model is ticked, cutouts against gradient accumulation steps, and frame sizes the 3D depth model can't handle. Start Render also reports input files that don't exist before any model loads.
- Loading a preset reports YAML mistakes by line and column, and settings pytti doesn't read along with the closest real setting.
- While a render runs, Windows doesn't go to sleep (the display can still turn off), and each render's log is saved as `render.log` in its run folder.

### Changed

- `launch.bat` re-applies the pytti-core patches on every start, so updates pulled with git take effect, and says when the installed packages are out of date.
- `install.bat` pins the packages it installs directly to tested versions and commits, can resume an interrupted install or update an existing one in place, and keeps pip away from the packages of other Pythons on the PC. pytti-core is pinned to the commit the patches are written for.
- The default 3D camera motion uses the PyTTI 5 notebook values. Pre-animation Steps now defaults to 80, so each frame is saved fully refined, and Backups to 0; Video Source mode raises it as needed.
- The ETA moved from the top of the live log into its own Progress box.
- Encode Video, Video Source mode and audio input use the ffmpeg that comes with the install, so ffmpeg no longer has to be installed separately.
- Encode Video defaults its FPS to the frame rate the run was rendered for, and converts the video to BT.709 and tags it, so players show the colors as rendered.
- Saving a preset keeps the settings the UI has no field for, such as `input_audio_filters`.
- Start Render stops with a message if the preset was edited outside PyTTI since it was loaded, and Save warns once before overwriting such edits.
- Opening `launch.bat` while PyTTI is already running points to the open window instead of starting a second UI.

### Removed

- The Allow Overwrite option, which had no effect: every render already gets its own folder.

### Fixed

- Video Source renders end when the source video runs out, an interrupted conversion no longer leaves a broken cached video behind, and Stop also stops pytti's ffmpeg.
- Video Source clips and video masks are converted again when the clip or the FPS setting changes, instead of reusing a copy made at the old frame rate. Conversion now works for clips with odd frame sizes, clips in read-only folders and clips with audio such as Opus or PCM, and the converted copy goes to `%TEMP%\pytti-video-cache` instead of next to the clip. A video mask shorter than the render holds its last frame.
- Windows paths such as `C:\images\ref.png` in direct image prompts and their masks.
- Direction masks such as `sky:3_u_0.3` and image masks such as `fog:2_[mask.png]` in Scenes applied the prompt to the wrong part of the frame.
- A render could hang when its output contained certain non-ASCII characters, for example a video or audio file whose name or tags use accented or non-Latin letters.
- Starting a render right after stopping one could mix their logs and leave the new render impossible to stop.
- Video encoding with gaps in the frame numbering, `%` in the path, or odd frame sizes (MP4). ProRes 4444 and ProRes HQ no longer overwrite each other. A failed encode keeps the previous video with the same settings, and the time an encode may take grows with the number of frames instead of stopping at 10 minutes.
- The wikiart VQGAN model downloads again: its original server is gone, so it comes from the mirror or pixray's GitHub release. imagenet and wikiart no longer download VGG16 and LPIPS weights, over 500 MB, that rendering doesn't use.
- An interrupted VQGAN model download no longer breaks every later VQGAN render: a damaged model file is deleted with an error that names it, and the next render downloads it again.
- 3D renders and depth stabilization no longer ask GitHub for the depth model's code on every render, which made them fail whenever GitHub answered with an error.
- Audio input: with no Audio Offset, a track whose length is a whole number of frames no longer stops the render as it starts, and an unreadable file or an offset past the end of the track gives a clear error.
- The VQGAN Model list offered names pytti rejects.
- The live log no longer jumps back to the bottom while you read it, and the UI stops polling when a render ends.
- The latest-frame preview follows the running render and skips frames that are still being written.
- Tooltips and FAQ text that contradicted pytti, such as `|` versus `||` for scenes and `t` being in seconds.

### Security

- Gradio's usage analytics are turned off. Earlier versions sent Gradio usage data, including the PC's public IP address, to Gradio's servers each time the UI started. The UI also listens only on this PC (127.0.0.1).

## 1.0.0-beta - 2026-03-13

First public version: a Gradio web UI for pytti-core, set up by `install.bat` in an embedded Python.

- Text-to-image and animation with the Limited Palette, Unlimited Palette and VQGAN image models, guided by one or more CLIP models.
- 2D and 3D camera motion with AdaBins depth estimation, and Video Source mode.
- Presets saved and loaded as Hydra YAML files, a live log with an ETA, and a preview of the latest frame.

Updates released under the same version through April 2026 added:

- Video encoding to MP4 (H.264), ProRes 4444 and ProRes HQ.
- Breath mode, zero-padded frame names, and a Save Every setting of 0 that matches Steps per Frame.
- A fix for Windows paths in the init image settings.
- Fields for Smoothing Weight, Cutout Border, Reset LR Each Frame, Pixel Size, Backups, Re-encode Each Frame, Audio Offset and the RN50x64 CLIP model.

On an install updated with `git pull`, breath mode, zero-padded frame names, Save Every 0 and the init image fix needed a reinstall to take effect, because `launch.bat` only started applying new pytti-core patches in 1.1.0-beta.

[Unreleased]: https://github.com/pxl-pshr/pytti/compare/v1.2.0-beta...HEAD
[1.2.0-beta]: https://github.com/pxl-pshr/pytti/releases/tag/v1.2.0-beta
[1.1.0-beta]: https://github.com/pxl-pshr/pytti/releases/tag/v1.1.0-beta
