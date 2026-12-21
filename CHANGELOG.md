# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.17.0] - 2026-12-21

### Changed

- Expanded the default image folder aliases (F8) to include `img`, `imgs`, `pic`, `picture`, `pictures`, `photo`, and `photos`.
- Expanded the default video folder aliases (N2) to include `vid`, `movie`, `movies`, `clip`, and `clips`.
- Preserved saved alias lists, including empty lists and previously saved defaults.

## [0.16.0] - 2026-12-21

### Changed

- Moved theme selection from Settings to **View → Theme…**. **Apply** now saves the theme and updates the app immediately without restarting. **Close** discards any unapplied selection.
- Kept existing theme preferences and the **System default** option.

## [0.15.0] - 2026-12-21

### Added

- Displayed the active file extensions and destination on R3 and made both editable from the rule’s Settings button.

### Fixed

- Updated the Conformant Folder preview to expand the Data folder and show one example per configured extension after editing R3 settings or re-enabling the rule.

## [0.14.0] - 2026-12-21

### Added

- Added a remembered `Open Folder and Quit on completion` checkbox after Cancel. It defaults to off and applies only to successful full runs.
- Added `build-this` and `release-this` agent skills for building the Windows installer, generating its SHA-256 checksum, and publishing GitHub releases.
- Documented the release policy in `AGENTS.md` to limit testing to changed behavior and skip running Setup on the user's machine.

### Fixed

- Centered the completion dialog over the main window and kept it above FolderConformer without a separate taskbar entry.

## [0.13.1] - 2026-11-14

### Fixed

- Reused an installed Visual C++ x64 redistributable when it meets Setup's required version, avoiding repeat downloads, installations, and Windows approval prompts.

## [0.13.0] - 2026-11-14

### Added

- Added editable, semicolon-separated folder aliases under File Settings > Folders for F8 (Single images folder) and N2 (Single videos folder). Both rules use the saved lists for checks and execution and match folder names without regard to case.
- Added `pics` and `vids` to the default image and video aliases. The rules rename or merge matching folders at the project root into the configured destinations.

### Fixed

- Fixed circular layout calculations in the Rules panel. The panel scrolls horizontally when narrow, and the rule list handles vertical scrolling and drag-to-reorder.

## [0.12.5] - 2026-11-06

### Fixed

- Added H2, B7, and M5 to the Allowed files tooltip, including the root-media-folder condition, so their settings gears find the shared setting.
- Center the completion dialog over the app window each time it opens, including after the app window has moved.

## [0.12.4] - 2026-11-06

### Fixed

- Added J1, S6, N4, and R3 to the shared Allowed files tooltip so their settings gears find the setting under File Settings through the existing rule-ID search.

## [0.12.3] - 2026-11-06

### Fixed

- Moved Allowed files to File Settings > Files and shared its saved list across N4, J1, S6, and R3 so allowed root files remain in place during collection as well as extension grouping.
- Applied the same root-file protection to H2, B7, and M5 when their media folder is configured as the project root, without exempting same-named files in subfolders.

## [0.12.2] - 2026-11-06

### Added

- Added a trailing move handle for drag-and-drop rule ordering using Qt Quick ListView, DragHandler, and DropArea, with an insertion indicator, edge scrolling, cancellation, and saved ordering.
- Added a settings gear before each rule's actions to open Settings with that rule ID in the search field.

### Changed

- Replaced the I2 ignored-filenames setting with N4 Allowed files, defaulting to `.forceGallery;folder.jpg;folder.png;folder.jpeg;`. N4 checks and execution leave these filenames in the root; I2 again moves all non-image files without filename exceptions.

## [0.12.1] - 2026-11-06

### Fixed

- Preserve `.forceGallery` in the image folder when I2 moves non-image files to the root.
- Added a saved I2 ignored-filenames setting under Rules > File Rules, defaulting to `.forceGallery;`. The semicolon-separated list matches full filenames case-insensitively and applies to Check, Check All, Run Once, and execution; an empty list disables exclusions.

## [0.12.0] - 2026-11-06

### Added

- Added a one-third-width settings sidebar with General, Rules, and File Settings groups and live search across setting titles and tooltips.
- Added File Rules and Folder Rules sections under Rules.

### Changed

- Moved existing configuration-folder and theme settings into General.
- Moved E1's filename field into Rules > File Rules, preserving its saved value and `.forceGallery` default.
- Moved extension lists, name-conflict handling, and destination folders into separate Files and Folders sections under File Settings, replacing the Files and Folders docks and their View menu entries.
- Preserved existing QSettings values, live preview updates, edit restrictions, and the Audio and Performance docks.
- Updated rule documentation and UI regression coverage for the settings layout and remaining docks.

## [0.11.1] - 2026-10-25

### Added

- Added an application screenshot to the README.

### Changed

- Moved rule behavior and configuration details into `docs/RULES.md`.
- Rewrote the README with concise features and executable installer instructions.

## [0.11.0] - 2026-10-25

### Added

- Added a completion dialog after conform rules finish successfully, with Open Folder, Open Folder and Quit, Quit, and Close actions.

## [0.10.2] - 2026-10-25

### Fixed

- Skip failed orientation checks for media with unusable ffprobe results, including zero or missing dimensions, instead of aborting the batch. H2 and B7 log the affected path and reason, leave that file in place for the rule, and continue processing. Read-only orientation checks report BAD for these files.
- Updated UI regression coverage for invalid-media warnings and preserved checks for worker failures when the input folder disappears.
- Set Python task output to UTF-8 so mise can read test output containing non-ASCII paths on Windows.

## [0.10.1] - 2026-10-23

### Fixed

- Isolated installer smoke tests under a unique application identity, runtime, cache, shortcuts, and uninstall registration so tests can run alongside an existing installation.
- Fixed uninstall cleanup of dependency files with paths longer than 260 characters.
- Passed the installer application identity explicitly to runtime provisioning, keeping production installation paths unchanged.

## [0.10.0] - 2026-10-23

### Added

- Added E1 to create an empty file at the project root, with a saved inline filename defaulting to `.forceGallery`, Check, and Run Once.
- Added the dockable Performance panel with saved thread counts for video orientation, image orientation, music detection, and rule checks.
- Added Clear Output and Go to Bottom beside Copy Output.

### Changed

- Bounded activity output to 1,000 lines and 100,000 characters, batched updates every 100 ms, and cleared displayed and queued output before each execution.
- Ran media analysis and read-only checks concurrently while keeping file moves, conflict numbering, and rule execution ordered.
- Renamed the preview dock to Conformant Folder and moved explanatory text and parentheticals into tooltips throughout the interface.
- Displayed remaining time as a right-aligned `ETA HH:MM:SS` beside the processing status.

### Fixed

- Included rule identifiers on progress, scanning, file actions, conflicts, music analysis, and check results.
- Serialized worker control messages and output, and isolated music models by thread.
- Preserved existing file contents when E1 targets an existing file and identified E1 as a file rule in the interface.
- Flushed queued activity output immediately when a worker fails or finishes.

## [0.9.0] - 2026-10-23

### Added

- Added a main-window Qt menu bar with File > Select Folder, the existing Settings and View actions, and Help > About with versioned framework/model credits and license links.
- Added release names and publication dates to the update dialog alongside installed/latest versions, release checking, the GitHub releases link, and download progress.
- Added opt-in V1 and I1 rules to recursively flatten the configured video and image folders, with Check, Run Once, saved ordering, and existing name-conflict handling.
- Added V2 and I2 rules to move direct non-video and non-image files into the input root for subsequent rules, using the configured extension lists.

- Added M5 to detect music in videos with the real pretrained YAMNet model, with Check, Run Once, ordered execution, conflict handling, and cancellable bounded audio analysis.
- Added the Music Video folder setting (default `with-music`) and a persistent Audio dock below Files with the saved music score threshold.
- Added setup-time, SHA-256-verified YAMNet and Microsoft runtime downloads, locked TensorFlow installation, and local model inference verification.
- Added licensed real-audio regression fixtures, whole-model/streaming parity checks, real video move tests, and an installed-GUI music smoke test.
- Documented the complete pretrained video music detection, Audio dock, rule, and online setup implementation plan.
- Loaded local development credentials from the git-ignored `.env` through mise.
- Added Check all beside Execute rules to check all enabled rules in their displayed order without changing files.
- Added a virtual Qt tree showing configured image, video, and Data destinations, landscape subfolders, and sample filenames for configured extensions.
- Made the target preview update live when folder names, extensions, or enabled rules change, including root extension groups for files without an enabled destination-moving rule.
- Added configured image and video sample filenames inside landscape preview folders.
- Added persistent application logging with worker output, tracebacks, process exit details, and Qt messages.

### Changed

- Replaced fixed Audio thresholds with autocomplete over the installed model’s 521 classes, Add/Remove controls, and per-class minimum scores persisted in QSettings and applied by Check and Execute.

- Exposed independent minimum scores for Music, Singing, and Humming in Audio, used by Check and Execute.

- Stopped music analysis at the first qualifying batch, terminating the decoder and skipping remaining audio tracks.

- Removed the Audio dock's model heading, explanatory paragraph, and tooltip; labeled its control Minimum music score.
- Disabled Remove empty dirs by default while preserving existing saved rule choices.

- Moved the input folder path and Browse controls into a dock that defaults to the top, with View-menu visibility, saved layout, and Reset Layout support.
- Moved the target folder preview, Collapse all, and Open all controls into a dock that defaults to the left, preserving live updates, expansion state, and independent scrolling.
- Replaced rule action labels with compact built-in Qt refresh, play, up, and down icons, retaining tooltips and accessible names.
- Moved Copy Output below the activity log.
- Changed landscape checks to probe only the first item in the configured landscape destination; missing or empty destinations report BAD.
- Made loose-file, image, video, data, and empty-directory checks stop at the first item that determines BAD without building complete file lists.
- Gave the target preview its own scrollable area, collapsed all levels by default, and added Collapse all and Open all controls.
- Kept application log entries across repeated runs.

### Fixed

- Delayed update installation until the application process fully exits, using a hidden helper waiting on an inherited Windows process handle.
- Released closed About dialogs so repeated opening does not retain hidden dialogs.
- Restored saved geometry after the first native show event to prevent window size and position drift on restart.
- Released native backing stores while Quick widgets are alive, then destroyed the host and QML engine during shutdown to prevent intermittent floating-preview exit crashes.
- Included flatten-only media destinations in the target preview.
- Kept non-media rules from renaming files already at the input root when a media folder is configured as `.`.

- Updated installer smoke-test worker arguments and landscape expectations to match the current application interface.
- Preserved input controls' busy-state locking and closed floating input and preview docks with the main window.
- Kept preview text, buttons, and tree readable across light and dark themes and larger fonts, and removed a duplicate View-menu keyboard mnemonic.
- Kept the rules list in place when expanding the preview and adjusted the window minimum height to keep controls accessible with larger text.

## [0.8.0] - 2026-10-22

### Added

- Added a Data destination in Folders (default `Data/`) and Data file extensions in Files (default `csv;db;txt;`).
- Added R3 to move matching data files into the configured Data folder, with checks, Run Once, saved settings, and conflict handling.

### Changed

- Removed redundant single-child QML layouts and explicitly bound nested components to their defining context.

### Fixed

- Kept action buttons visible at larger text sizes by stacking the processing and output groups when the window is narrow.
- Kept data files already in the destination unchanged when the Data folder is set to the input root, including with conflict numbering enabled.

## [0.7.2] - 2026-10-22

### Changed

- Renamed H2 and B7 to "Move landscape and square videos" and "Move landscape and square images".

## [0.7.1] - 2026-10-21

### Added

- Added `ERR` status for failed checks, including workers that cannot start, while preserving failure details in the log.

### Fixed

- Fixed H2 and B7 checks to return `BAD` when their configured media folder is missing; missing or inaccessible input folders still report an error.

## [0.7.0] - 2026-10-21

### Added

- Added an image/video/other media-type column after each rule's file/folder type.
- Added N4, F8, and N2 checks for remaining loose files and immediate folders needing renaming; every rule now has a Check action.
- Added H2 and B7 checks: BAD while landscape or square files remain in their media folders, including skipped conflicts; OK when none remain.
- Added B7 to move landscape and square images directly inside the configured photo folder into its landscape subfolder.

- Added permanent, randomly assigned letter–number rule identifiers before the file/folder labels, unchanged by reordering or restarts.
- Added a check-status column after each rule identifier, showing `-` for unchecked/unknown, and a Check button before Run Once.
- Added J1 and S6 checks showing BAD while files remain to move and OK when clear, including skipped name conflicts.
- Added K9 (Remove empty dirs), with recursive removal of empty subdirectories and a check for remaining empty directories.

### Changed

- Renamed F8/N2 to Single images folder / Single videos folder; create missing configured destinations, rename legacy folders, and merge existing contents while respecting name conflicts. Their checks include missing destinations and pending merges.
- Removed configured paths from rule names.
- Restricted H2 to configured video extensions directly inside the video folder, with landscape output inside that folder; preserved aspect-ratio and name-conflict handling.
- Renamed N4 to Group loose files by extension and limited file grouping to the input folder root.
- Made scan depth rule-specific: root-level file and rename rules, bounded J1/S6 scans, and recursive K9 cleanup.
- Changed J1 to move root image files and files directly inside image-extension folders at the root or inside the configured photo folder into that photo folder, respecting name-conflict settings without recursive scanning.
- Changed S6 to move root video files and files directly inside video-extension folders at the root or inside the configured video folder into that video folder, respecting name-conflict settings without recursive scanning.

### Removed

- Removed the explanatory footer from the rules panel.
- Removed Include subdirectories, its saved setting access, worker option, global recursive traversal, and obsolete UI text.
- Removed the unused folder-move branch and counter from processing summaries.

### Fixed

- Kept rule names readable in narrow windows with horizontal scrolling for the rules table.
- Corrected J1 and S6 to show file as their operation type.
- Moved checks into a worker process so media probing and directory scans do not block the UI.
- Cleared previous results before rechecking and after landscape-folder changes; failed checks retain unknown status and expose their worker error.

## [0.6.4] - 2026-10-20

### Changed

- Renamed the main processing button to Execute rules.
- Moved Open Output Folder and Copy Output to the right end of the processing controls row.

## [0.6.3] - 2026-10-20

### Changed

- Prepared the public release of the native Folders and Files docks, saved layouts, Reset Layout, and optional file-conflict enumeration.

## [0.6.2] - 2026-10-20

### Changed

- Added View > Reset Layout below a separator to restore both docks to their default positions using Qt's built-in state restoration.
- Added a saved Files dock checkbox to enumerate conflicting file names with `_1`, `_2`, and later suffixes; unchecked conflicts are logged and skipped without stopping processing.
- Saved and restored the main window geometry and both docks' layout, sizes, floating positions, and visibility through Qt's built-in state APIs and QSettings.

## [0.6.1] - 2026-10-20

### Changed

- Moved the video and image extension controls into a native Files dock below Folders on the right, with View > Files to hide or reopen it.

## [0.6.0] - 2026-10-20

### Changed

- Moved all three destination folder controls out of the Folders field group into a native, movable Qt dock widget, initially docked on the right.
- Added View > Folders to hide or reopen the dock and preserved automatic settings, destination validation, themes, and processing/update locks.

## [0.5.4] - 2026-10-19

### Changed

- Moved Download Update and Quit and Install beside the other update buttons and sized the Software Update dialog to fit the row.

## [0.5.3] - 2026-10-19

### Added

- Added a checked-by-default Launch FolderConformer checkbox on the installer's completion page, skipped during silent installations.

## [0.5.2] - 2026-10-19

### Added

- Added Run Once before each rule's move buttons to run that rule alone without changing saved rule settings.
- Added Open Output Folder at the bottom left beside the output controls.

## [0.5.1] - 2026-10-19

### Added

- Added the MIT license and included it in the installed application and Python package.
- Added the standard Inno Setup license agreement page requiring acceptance during interactive installation.

## [0.5.0] - 2026-10-19

### Added

- Added File > Settings with Data and Appearance field groups and moved the configuration folder controls into Data.
- Added a qt-themes dropdown persisted through QSettings and a Restart & Apply button to relaunch with the selected theme.
- Added a right-aligned Copy Output button below the activity log to select and copy all output to the clipboard.
- Added File > Select Folder.. to set the input folder through the existing picker, followed by a divider and Quit.

### Changed

- Selected Blender as the default theme for new configurations while preserving saved theme choices.
- Replaced custom rounded rule badges with standard Qt labels.
- Renamed Help > Extras to Help > Install for File Explorer and simplified the dedicated installation dialog to an explanation, status, and Install / Close buttons.

### Fixed

- Applied theme palettes to QML windows and their controls, including active, inactive, and disabled colors.

## [0.4.1] - 2026-10-19

### Added

- Added blue and pink icons and logotypes in engineering and casual styles.

### Changed

- Applied the blue engineering icon to the application, Explorer integration, installer, uninstall entry, and shortcuts.
- Added the blue engineering logotype to the README with a maximum width of 640 pixels.

## [0.4.0] - 2026-10-19

### Added

- Added Help > Check for updates.. with a window-modal Software Update dialog, GitHub Releases checks, installer downloads, and explicit quit-and-install.
- Added updater checks for numeric version ordering, exact installer selection, responsive networking, progress and button states, blocked busy dismissal, and installation after shutdown.
- Added Help > Extras with per-user File Explorer installation for folders, folder backgrounds, and drives, opening the selected folder without starting processing.
- Added Folders controls for landscape, video, image, and user configuration folders, with Browse and Open actions for the configuration folder.
- Added Files controls for semicolon-separated video and image extension lists, initialized with the existing extension lists.

### Changed

- Matched installer filenames to the updater's platform and architecture lookup while retaining the existing installation identity and location.
- Sourced folder-rule destinations and extension matches from the saved controls and reflected destination changes in rule labels.
- Saved the new controls through QSettings and retained the selected configuration location across restarts.
- Made the settings groups scroll while keeping processing controls and the log visible.
- Replaced the bundled Windows runtime with an online installer that downloads verified uv, installs managed Python, and syncs locked dependencies into a platformdirs user-data venv.
- Installed FFmpeg and ffprobe during setup through the uv-managed dependency instead of embedding executables in Setup.
- Launched the installed Python package directly and removed the PyInstaller build.

## [0.3.0] - 2026-10-19

### Added

- Added the `uv run folderconformer` application entry point.
- Added a persistent Include subdirectories checkbox, disabled by default, for recursive scanning.
- Added rules to rename `image` / `images` folders to `photo` and `video` / `videos` folders to `video`.
- Added rules to group image extension folders under `photo` (excluding GIF) and video extension folders under `video`.
- Added file/folder rule labels, per-file progress, and completion counts for moved files and changed folders.
- Added regression checks for all six rules, recursive scanning, collisions, UI autosave, and restoration in a fresh process.

### Changed

- Stored automatically saved control values and rule order in QSettings at the platformdirs user configuration path.
- Applied all six individually enabled rules in the configured order, including folder rules between file rules.
- Rebuilt the Windows installer with bundled FFmpeg/ffprobe and the complete six-rule pipeline.

## [0.2.0] - 2026-10-19

### Added

- Added a standard Qt Quick interface with folder selection and individually enabled, reorderable rules.
- Added ffprobe scanning for landscape and square media with a configurable destination folder.
- Added extension grouping and sequential nested rule destinations.
- Added persistent folder, rule order, toggle, and destination settings through QSettings.
- Added bundled FFmpeg tools and a Windows Inno Setup installer.
