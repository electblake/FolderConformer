# Rules

## Execution and ordering

Select a folder, enable the desired rules, use **Move up / Move down** to set their order, and choose **Execute rules**. Rules define their own scan depth: N4 processes loose files at the input root, H2, B7, and M5 process direct files in their configured video and photo folders, F8 and N2 create or consolidate their media folders, J1, S6, and R3 inspect their specific extension folders, and K9 removes empty directories recursively.

Each rule has a permanent letter–number identifier. Identifiers stay with their rules across reordering and restarts; they do not indicate execution order.

Each rule runs at its position in the list. H2 and B7 organize files inside their respective media folders; N4 only groups input-root files by extension. Run J1/S6 before B7/H2 to collect loose media before sorting it by aspect ratio. Disabled rules do not run. Existing same-name files are never replaced. In **File > Settings > File Settings > Files**, enable **Resolve name conflicts** to use the first available numbered name before the extension, such as `photo_1.jpg`. This checkbox is saved and defaults to unchecked: conflicting files stay in their source location, are logged as skipped, and processing continues. Other failures remain visible in the log.

## Media folders, extensions, and empty directories

- **H2 — Move landscape and square videos:** inspect matching video files directly inside the configured video folder. Files with displayed width/height ≥ 1 move into its configured landscape subfolder (default `video/Landscape-FULL/`).
- **B7 — Move landscape and square images:** apply the same aspect-ratio behavior to matching image files directly inside the configured photo folder (default destination `photo/Landscape-FULL/`). Both rules use their configured extension lists, account for sample aspect ratio and rotation through ffprobe, and respect Resolve name conflicts. Portraits, other file types, input-root media, and deeper subfolders stay in place. Neither rule is recursive.
- **N4 — Group loose files by extension:** only files directly in the input folder go into lowercase final-extension folders, such as `txt` or `png`. Files without an extension go into `no-extension`. N4 leaves files listed in **File > Settings > File Settings > Files > Allowed files** in the root. The semicolon-separated list defaults to `.forceGallery;folder.jpg;folder.png;folder.jpeg;`, matches full filenames case-insensitively, and trims surrounding spaces. Clear the list to allow no exceptions.

- **F8 — Single images folder:** rename or merge matching folders into the configured image folder, creating it if needed. The default image folder aliases are `image;images;pics;img;imgs;pic;picture;pictures;photo;photos`.
- **N2 — Single videos folder:** rename or merge matching folders into the configured video folder, creating it if needed. The default video folder aliases are `video;videos;vids;vid;movie;movies;clip;clips`. Both rules merge shared subdirectories and skip or number conflicting names according to Resolve name conflicts. Empty merged source folders are removed.
- **J1 — Move images into images folder:** move matching image files from the input root, and files directly inside image-extension folders at the root or inside the configured photo folder, into that photo folder (default `photo/`). For example, `jpg/image.jpg` and `photo/jpg/image.jpg` move to `photo/image.jpg`. Uses the configured image extensions (`jpg`, `jpeg`, `png`, `webp`, and `heic` by default; GIF excluded). Direct sidecar files move with the extension-folder contents. Deeper folders stay in place without recursive scanning. Empty folders remain for K9, and name conflicts are skipped or numbered according to Resolve name conflicts.
- **S6 — Move videos into videos folder:** move matching video files from the input root into the configured video folder (default `video/`). Also move files directly inside video-extension folders at the input root or directly inside the video folder, such as `mp4/clip.mp4` and `video/mp4/clip.mp4`, into `video/clip.mp4`. Extension folders use the configured video extension list; their direct files, including sidecar files, move together. Deeper folders and unrelated folders stay in place without recursive scanning. Empty source folders remain for K9. Name conflicts are skipped or numbered according to Resolve name conflicts.
- **R3 — Move data files into Data folder:** move matching files from the input root and directly inside configured extension folders at the root or inside the Data folder into the configured Data destination (default `Data/`). The Data file extensions setting defaults to `csv;db;txt;`. Only matching files move; unrelated files and deeper folders stay in place. Supports Check, Run Once, reordering, disabling, and Resolve name conflicts.
- **K9 — Remove empty dirs:** recursively remove empty subdirectories, including parents that become empty after their children are removed. The selected input folder is kept.

Edit the semicolon-separated lists under **File > Settings > File Settings > Folders**. Saved lists replace the defaults and remain unchanged on upgrade. Matching ignores case and surrounding spaces in the lists and requires a whole folder name. For example, `ImG` and `ViD` match by default, while `ImG-backup` and `ViD-backup` do not. F8 and N2 consolidate only the matching folders at the input root, preserving their nested structure when merging. Clearing a list disables alias matching for that rule.

## Flattening and non-media files

**V1 — Flatten videos folder** and **I1 — Flatten images folder** recursively move every nested file into the configured media folder's root, including files in landscape/music subfolders. Both default to off. Empty subfolders remain unless **K9 — Remove empty dirs** is enabled; K9 now also defaults to off. Existing saved toggles are preserved.

**V2 — Move non-video files to root** and **I2 — Move non-image files to root** move direct files whose extensions are absent from the corresponding configured extension list into the selected input folder. These rules default to on and do not scan subfolders. Move them after flattening and before collection, data, or extension rules to process misplaced files in the same run. Rules added to saved configurations are appended, preserving the existing order.

All four rules support Check and Run Once and use the existing name-conflict setting.


## Empty-file creation

**E1 — Create empty file:** create the filename configured in **File > Settings > Rules > File Rules** (default `.forceGallery`) in the selected project root. Existing file contents are preserved. The rule defaults to off and supports Check, Run Once, saved ordering, and filename persistence. Place it after extension grouping to keep the marker at the root.

## Checks

**Check** is available for every rule. N4 shows **BAD** while loose files remain at the input root. F8 and N2 show **BAD** when their configured destination is missing or immediate legacy folders remain to rename or merge, including skipped conflicts. They show **OK** when no work remains. H2 and B7 show **BAD** when their configured media folder is missing or while landscape or square files remain directly inside it, including skipped conflicts, and **OK** when the folder exists and none remain. Failed checks show **ERR**, with the failure details retained in the log. J1, S6, and R3 show **BAD** while eligible files remain in their source locations, including skipped conflicts, and **OK** when clear. K9 shows **BAD** if empty subdirectories remain and **OK** otherwise. Checks run in a worker process and do not change files. Results start as **-** and clear when the input folder or image/video/data/landscape configuration changes, or when rule execution starts. Click Check again to refresh.

## Configuration

**Allowed files** under **File Settings > Files** is shared by rules that move direct files out of the project root: N4, J1, S6, and R3. H2, B7, and M5 also honor it when their configured media folder is the project root. The default is `.forceGallery;folder.jpg;folder.png;folder.jpeg;`; existing saved values are retained. Matching is by full filename, ignores case and surrounding spaces, and applies only at the root. Same-named files in subfolders remain eligible for their rules.

**File > Settings** has General, Rules, and File Settings groups in its left sidebar. Search matches setting titles and tooltips, hiding nonmatching settings and groups.

Under **File Settings**, the **Folders** section contains the landscape destination (default `Landscape-FULL`), Music Video folder (default `with-music`), video destination (default `video/`), image destination (default `photo/`), and Data destination (default `Data/`). Folder rules use these configured destinations. The **Files** section contains semicolon-separated video, image, and data extension lists and **Resolve name conflicts**. The defaults are the lists above; add `gif` to the image list to include GIF folders. Matching ignores case, surrounding whitespace, and leading dots.

The input folder, destination folders, extension lists, all rule toggles and rule order save automatically using QSettings in the platformdirs user configuration directory (`%LOCALAPPDATA%/FolderConformer/FolderConformer.ini` on Windows). The main window geometry and remaining docks' positions, sizes, floating state, and visibility are saved on close and restored on the next launch using Qt's built-in state APIs. In **File > Settings > General > Data**, browse for a different configuration folder or edit its path and finish editing to save the current settings there. The default configuration file remembers that location for future launches. **Open** opens the selected configuration folder.

## Performance and activity

The **Performance** dock starts on the left below **Conformant Folder**. Its **Processing threads** group saves separate counts (1–64, default 1) for video orientation (H2), image orientation (B7), music detection (M5), and rule checks. Each music thread loads its own model, so more music threads use more memory. Counts cannot be edited during processing. Use **View > Performance** to reopen the dock; its placement and visibility are saved with the window layout.

Media analysis runs concurrently within each rule, while file moves, conflict numbering, progress, and rule order remain coordinated. Rule checks can run concurrently because they only read files. Pause/Stop synchronizes worker checkpoints; Cancel terminates the worker process. Folder changes, extension grouping, empty-file creation, and update/installation operations remain sequential.

The activity window retains at most 1,000 lines and 100,000 characters, with updates batched every 100 ms. Rule activity includes its permanent identifier. **Clear Output** clears displayed and queued output, each new execution clears previous output, and **Go to Bottom** scrolls to the latest entry. The disk log retains complete output. Remaining time appears as **ETA HH:MM:SS** beside the status.

## Video music detection

**M5 — Move videos containing music** analyzes every audio track and channel of matching videos directly inside the configured video folder using Google's pretrained YAMNet 1. Music-positive files move into its **Music Video folder**, default `video/with-music/`. Photos, input-root files, and nested folders are outside this rule. Files without audio remain in place. Decoder/model failures stop the worker and appear in the activity log.

The **Audio** dock starts on the right. Type a class name and select an autocomplete result, then Add it. Each selected class has its own minimum score and Remove button. The list comes from the installed YAMNet class map (all 521 classes). Music, Singing, and Humming are selected by default, each at `0.504`; selections and scores persist in QSettings. Any selected class reaching its score triggers the rule; an empty selection matches nothing. Thresholds are app post-processing, and lower values match more readily. The score is not a probability of correctness. Folder names, extensions, and conflict handling are configured under **File > Settings > File Settings**. Audio supports View-menu visibility, dragging/floating, saved layouts, and Reset Layout.

Check runs the actual classifier without moving anything. BAD means a music-positive file remains eligible to move, including a name conflict; OK means no work remains. Run Once and Execute rules perform real moves using the existing conflict setting. Pause/Stop is acknowledged between bounded audio batches; stopping leaves the current video unmoved. Cancel terminates the worker.

Run video collection before music detection. Landscape and Music both scan direct children: whichever runs first takes a video matching both. To prioritize music, order video collection, Music, then Landscape. Neither rule scans inside the other's destination.

YAMNet supplies its own features and trained weights. FFmpeg decodes video audio to 16 kHz float PCM; each channel is classified separately so opposing channels cannot cancel. Music, Singing, and Humming scores contribute to the presence decision, including music under speech. Analysis stops after the first batch containing a Music, Singing, or Humming score at or above its corresponding threshold. One matching window is sufficient. Batches contain eight windows (4.335 seconds of audio); remaining audio and tracks are skipped after a match. Negative files are scanned through the end. Evidence times are relative to the decoded audio track.

This is a pretrained classifier, with imperfect recognition. The small real-recording evaluation caught a whale-song false positive; it does **not** establish 95% recall or a 1% false-positive rate. See [measured results and limitations](music-detection-results.md). No training or externally supplied model is required to use the feature.

Setup downloads the pinned YAMNet v1 archive from Kaggle, verifies its SHA-256, and installs it below the private venv's `models/yamnet/1` directory. No Kaggle account/API key is required for this public archive. TensorFlow and its dependencies are installed through the lockfile. Microsoft's signed Visual C++ runtime is downloaded and installed by Setup and may request Windows approval. No model or dependency binaries are embedded in the application installer. Classification runs offline and never downloads a missing model.

For development, run `mise run prepare-model` once before using Music. `mise run test` also prepares the model and licensed regression recordings. Evaluate the real model on encoded videos with `uv run python packaging/evaluate_music.py validation` and `uv run python packaging/evaluate_music.py test`. Test fixtures and generated videos stay under `build/music/`; source URLs, hashes, and attribution are recorded in `tests/music-fixtures.json`.

Use the settings gear on a rule row to open Settings with that rule ID in the search field. Drag the move handle at the far right to reorder rules; the insertion marker shows the drop position and the list scrolls at its edges. Release to save the order, or press Escape/drop outside the list to cancel. The up/down buttons remain available.
