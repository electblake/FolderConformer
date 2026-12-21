import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QGuiApplication
from static_ffmpeg.run import get_platform_dir

from folderconformer.workers import DEFAULT_WORKER_THREADS, RULE_IDENTIFIERS
from folderconformer.pipeline import DEFAULT_IMAGE_FOLDER_ALIASES, DEFAULT_VIDEO_FOLDER_ALIASES, RunControl, check_rule, conform, empty_directories, image_files, is_landscape, video_files


ROOT = Path(__file__).resolve().parent.parent
FFMPEG = Path(get_platform_dir()) / "ffmpeg.exe"
FFPROBE = Path(get_platform_dir()) / "ffprobe.exe"
APP = QApplication.instance() or QApplication([])
FOLDER_FILES = ("video/", "photo/",
                "mp4;ts;m4v;wmv;avi;mov;mkv;webm;mpg;mpeg;mts;m2ts;m2v;vob;flv;3gp;3g2;ogv;asf",
                "jpg;jpeg;png;webp;heic", "Data/", "csv;db;txt;")


class PipelineTests(unittest.TestCase):
    def test_allowed_root_files_apply_to_image_video_and_data_collection(self):
        for rule_id, destination, extension, name in (
            ("photo_extensions", "photo", "jpg", "folder.jpg"),
            ("video_extensions", "video", "mp4", "keep.mp4"),
            ("data_extensions", "Data", "csv", "keep.csv"),
        ):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                root.mkdir()
                (root / name).write_text("root")
                allowed = " " + name.upper() + ";;"
                self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide",
                                            extension_allowed_files=allowed), "OK")
                (root / extension).mkdir()
                (root / extension / name).write_text("nested")
                (root / ("move." + extension)).write_text("move")
                self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide",
                                            extension_allowed_files=allowed), "BAD")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            *FOLDER_FILES, extension_allowed_files=allowed)
                self.assertEqual((root / name).read_text(), "root")
                self.assertEqual((root / destination / name).read_text(), "nested")
                self.assertEqual((root / destination / ("move." + extension)).read_text(), "move")
                self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide",
                                            extension_allowed_files=allowed), "OK")
                self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide",
                                            extension_allowed_files=""), "BAD")

    def test_allowed_root_files_survive_collection_and_extension_rule_sequence(self):
        (self.folder / "folder.jpg").write_text("cover")
        (self.folder / ".forceGallery").write_text("marker")
        (self.folder / "photo.jpg").write_text("photo")
        rules = [{"id": rule, "enabled": True} for rule in
                 ("photo_extensions", "video_extensions", "data_extensions", "extension")]
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, rules, "Wide", FFPROBE, *FOLDER_FILES)
        self.assertEqual((self.folder / "folder.jpg").read_text(), "cover")
        self.assertEqual((self.folder / ".forceGallery").read_text(), "marker")
        self.assertTrue((self.folder / "photo/photo.jpg").is_file())
        for rule in rules:
            self.assertEqual(check_rule(self.folder, rule["id"], *FOLDER_FILES, FFPROBE, "Wide"), "OK")

    def test_allowed_files_skip_analysis_when_media_folder_is_project_root(self):
        for rule_id in ("landscape", "landscape_images", "music_videos"):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                root.mkdir()
                (root / "keep.jpg").write_text("not media")
                with contextlib.redirect_stdout(io.StringIO()), \
                        patch("folderconformer.pipeline.is_landscape") as orientation, \
                        patch("folderconformer.pipeline.MusicAnalysis.__call__") as music:
                    conform(root, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            ".", ".", "jpg", "jpg", "Data", "csv", extension_allowed_files="keep.jpg;")
                    orientation.assert_not_called()
                    music.assert_not_called()
                    if rule_id == "music_videos":
                        self.assertEqual(check_rule(root, rule_id, ".", ".", "jpg", "jpg", "Data", "csv",
                                                    FFPROBE, "Wide", extension_allowed_files="keep.jpg;"), "OK")
                        music.assert_not_called()
                self.assertEqual((root / "keep.jpg").read_text(), "not media")

    def test_n4_allowed_files_check_and_move(self):
        for name in (".forceGallery", "keep.txt", "move.txt", "keep.txt.bak"):
            (self.folder / name).write_text(name)
        self.assertEqual(check_rule(self.folder, "extension", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        allowed = " .FORCEGALLERY ; KEEP.txt;; "
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "extension", "enabled": True}], "Wide", FFPROBE,
                    *FOLDER_FILES, extension_allowed_files=allowed)
        for name in (".forceGallery", "keep.txt"):
            self.assertEqual((self.folder / name).read_text(), name)
        self.assertTrue((self.folder / "txt/move.txt").is_file())
        self.assertTrue((self.folder / "bak/keep.txt.bak").is_file())
        self.assertEqual(check_rule(self.folder, "extension", *FOLDER_FILES, FFPROBE, "Wide",
                                   extension_allowed_files=allowed), "OK")
        self.assertEqual(check_rule(self.folder, "extension", *FOLDER_FILES, FFPROBE, "Wide",
                                   extension_allowed_files=""), "BAD")
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "extension", "enabled": True}], "Wide", FFPROBE,
                    *FOLDER_FILES, extension_allowed_files="")
        self.assertTrue((self.folder / "no-extension/.forceGallery").is_file())
        self.assertTrue((self.folder / "txt/keep.txt").is_file())

    def test_n4_default_allows_marker_and_folder_images(self):
        names = (".forceGallery", "folder.jpg", "folder.png", "folder.jpeg")
        for name in names:
            (self.folder / name).write_text(name)
        self.assertEqual(check_rule(self.folder, "extension", *FOLDER_FILES, FFPROBE, "Wide"), "OK")
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "extension", "enabled": True}], "Wide", FFPROBE, *FOLDER_FILES)
        for name in names:
            self.assertEqual((self.folder / name).read_text(), name)

    def test_i2_no_longer_excludes_marker(self):
        media = self.folder / "photo"
        media.mkdir()
        (media / ".forceGallery").write_text("preserved")
        self.assertEqual(check_rule(self.folder, "non_image_to_root", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "non_image_to_root", "enabled": True}], "Wide", FFPROBE, *FOLDER_FILES)
        self.assertEqual((self.folder / ".forceGallery").read_text(), "preserved")
        self.assertFalse((media / ".forceGallery").exists())

    def test_create_empty_file_in_root_and_preserve_existing_content(self):
        rules = [{"id": "create_empty_file", "enabled": True}]
        self.run_rules([{"id": "create_empty_file", "enabled": False}])
        self.assertFalse((self.folder / ".forceGallery").exists())
        self.assertEqual(check_rule(self.folder, "create_empty_file", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        self.run_rules(rules)
        marker = self.folder / ".forceGallery"
        self.assertEqual(marker.read_bytes(), b"")
        self.assertEqual(check_rule(self.folder, "create_empty_file", *FOLDER_FILES, FFPROBE, "Wide"), "OK")
        marker.write_text("existing")
        self.run_rules(rules)
        self.assertEqual(marker.read_text(), "existing")
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, rules, "Wide", FFPROBE, *FOLDER_FILES, empty_file_name="custom.marker")
        self.assertEqual((self.folder / "custom.marker").read_bytes(), b"")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)

    def media(self, name, size="80x40", *extra):
        path = self.folder / name
        subprocess.run([str(FFMPEG), "-v", "error", "-f", "lavfi", "-i",
                        f"color=c=red:s={size}:d=0.1", *extra, "-frames:v", "1", str(path)],
                       check=True, capture_output=True)
        return path

    def run_rules(self, rules, enumerate_conflicts=False):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            conform(self.folder, rules, "Landscape-FULL", FFPROBE, *FOLDER_FILES,
                    enumerate_conflicts=enumerate_conflicts)
        identifiers = "|".join(RULE_IDENTIFIERS[rule["id"]] for rule in rules if rule["enabled"])
        for line in output.getvalue().splitlines():
            if not line.startswith("Completed: "):
                self.assertRegex(line, rf"^(?:\[\d+/\d+\] )?\[(?:{identifiers})\] ")

    def test_flatten_and_non_media_rules_follow_configured_folders_and_order(self):
        for media, flatten, cleanup, extension in (
            ("Clips", "flatten_videos", "non_video_to_root", "MP4"),
            ("Pictures", "flatten_images", "non_image_to_root", "JPG"),
        ):
            with self.subTest(rule=flatten):
                destination = self.folder / media
                nested = destination / "album/deep"
                nested.mkdir(parents=True)
                (nested / f"media.{extension}").write_text("media")
                (nested / "notes.txt").write_text("notes")
                (nested / "LICENSE").write_text("license")
                settings = ("Clips", "Pictures", " .mp4; ", " .jpg; ", "Data", "txt")
                def status(rule):
                    return check_rule(self.folder, rule, *settings, FFPROBE, "Wide")
                self.assertEqual(status(flatten), "BAD")
                self.assertEqual(status(cleanup), "OK")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": flatten, "enabled": False}], "Wide", FFPROBE, *settings)
                self.assertTrue((nested / "notes.txt").exists())
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": flatten, "enabled": True}], "Wide", FFPROBE, *settings)
                self.assertTrue(nested.is_dir())
                self.assertEqual(status(flatten), "OK")
                self.assertEqual(status(cleanup), "BAD")
                (nested / "untouched.txt").write_text("nested")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": cleanup, "enabled": True},
                                          {"id": "data_extensions", "enabled": True},
                                          {"id": "extension", "enabled": True}],
                            "Wide", FFPROBE, *settings, enumerate_conflicts=True)
                self.assertEqual(status(cleanup), "OK")
                self.assertEqual((destination / f"media.{extension}").read_text(), "media")
                self.assertEqual((nested / "untouched.txt").read_text(), "nested")
                self.assertEqual((self.folder / "Data/notes.txt").read_text(), "notes")
                self.assertEqual((self.folder / "no-extension/LICENSE").read_text(), "license")

    def test_media_folder_moves_preserve_conflicts_and_support_enumeration(self):
        for rule, media, nested in (("flatten_videos", "video", True),
                                    ("flatten_images", "photo", True),
                                    ("non_video_to_root", "video", False),
                                    ("non_image_to_root", "photo", False)):
            with self.subTest(rule=rule):
                source = self.folder / media / rule / "same.txt" if nested else self.folder / media / "same.txt"
                source.parent.mkdir(parents=True, exist_ok=True)
                target = self.folder / media / "same.txt" if nested else self.folder / "same.txt"
                target.write_text("original")
                source.write_text("incoming")
                self.run_rules([{"id": rule, "enabled": True}])
                self.assertEqual(source.read_text(), "incoming")
                self.assertEqual(target.read_text(), "original")
                self.run_rules([{"id": rule, "enabled": True}], enumerate_conflicts=True)
                self.assertFalse(source.exists())
                self.assertEqual(target.read_text(), "original")
                self.assertEqual(target.with_name("same_1.txt").read_text(), "incoming")
                target.unlink()
                target.with_name("same_1.txt").unlink()

    def test_non_media_rules_do_not_rename_files_already_at_input_root(self):
        source = self.folder / "notes.txt"
        source.write_text("unchanged")
        settings = (".", ".", "mp4", "jpg", "Data", "txt")
        for rule_id in ("non_video_to_root", "non_image_to_root"):
            with self.subTest(rule=rule_id):
                self.assertEqual(check_rule(self.folder, rule_id, *settings, FFPROBE, "Wide"), "OK")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            *settings, enumerate_conflicts=True)
                self.assertEqual(source.read_text(), "unchanged")
                self.assertEqual(list(self.folder.iterdir()), [source])

    def test_flatten_duplicate_nested_names_is_repeatable_and_preserves_contents(self):
        for rule_id, media in (("flatten_videos", "video"), ("flatten_images", "photo")):
            with self.subTest(rule=rule_id):
                for name in ("a", "b"):
                    directory = self.folder / media / name / "deep"
                    directory.mkdir(parents=True)
                    (directory / "same.txt").write_text(name)
                rules = [{"id": rule_id, "enabled": True}]
                self.run_rules(rules)
                self.assertEqual((self.folder / media / "same.txt").read_text(), "a")
                self.assertEqual((self.folder / media / "b/deep/same.txt").read_text(), "b")
                self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
                self.run_rules(rules, enumerate_conflicts=True)
                self.run_rules(rules, enumerate_conflicts=True)
                self.assertEqual((self.folder / media / "same_1.txt").read_text(), "b")
                self.assertFalse((self.folder / media / "same_2.txt").exists())
                self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "OK")

    def test_new_media_rules_stop_before_moving_files(self):
        for rule_id, media in (("flatten_videos", "video"), ("flatten_images", "photo"),
                               ("non_video_to_root", "video"), ("non_image_to_root", "photo")):
            with self.subTest(rule=rule_id):
                directory = self.folder / media / "nested" if rule_id.startswith("flatten") else self.folder / media
                directory.mkdir(parents=True, exist_ok=True)
                source = directory / "notes.txt"
                source.write_text("unchanged")
                control = RunControl()
                with patch("sys.stdin", io.StringIO("continue\nstop\n")), contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            *FOLDER_FILES, control=control)
                self.assertTrue(control.stopped)
                self.assertEqual(source.read_text(), "unchanged")

    def test_landscape_checks_report_missing_default_folders_as_bad(self):
        for rule_id in ("landscape", "landscape_images"):
            with self.subTest(rule=rule_id):
                self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_file_checks_stop_after_first_matching_root_entry(self):
        witness = self.folder / "witness.txt"
        witness.write_text("content")
        with os.scandir(self.folder) as entries:
            entry = next(entries)

        def first_only():
            yield entry
            self.fail("Check continued after finding a matching file")

        for rule_id in ("extension", "video_extensions", "photo_extensions", "data_extensions"):
            with self.subTest(rule=rule_id), patch("folderconformer.pipeline.os.scandir") as scan:
                scan.return_value = contextlib.nullcontext(first_only())
                self.assertEqual(check_rule(self.folder, rule_id, "video", "photo", "txt", "txt",
                                            "Data", "txt", FFPROBE, "Wide"), "BAD")
                scan.assert_called_once_with(self.folder)

    def test_file_checks_stop_inside_first_matching_container(self):
        real_scan = os.scandir
        for rule_id, destination in (("video_extensions", "video"), ("photo_extensions", "photo"),
                                     ("data_extensions", "Data")):
            for in_destination in (False, True):
                with self.subTest(rule=rule_id, in_destination=in_destination):
                    root = self.folder / f"{rule_id}-{in_destination}"
                    container = root / destination / "txt" if in_destination else root / "txt"
                    container.mkdir(parents=True)
                    (container / "witness.txt").write_text("content")

                    @contextlib.contextmanager
                    def scan(path):
                        with real_scan(path) as entries:
                            entry = next(entries)

                        def first_only():
                            yield entry
                            self.fail("Check continued after finding a matching container file")

                        yield first_only()

                    with patch("folderconformer.pipeline.os.scandir", side_effect=scan):
                        self.assertEqual(check_rule(root, rule_id, "video", "photo", "txt", "txt",
                                                    "Data", "txt", FFPROBE, "Wide"), "BAD")

    def test_file_checks_do_not_scan_entries_without_configured_extensions(self):
        def unexpected_entries():
            self.fail("No configured extensions means there can be no matching files")
            yield

        for rule_id in ("video_extensions", "photo_extensions", "data_extensions"):
            with self.subTest(rule=rule_id), patch("folderconformer.pipeline.os.scandir") as scan:
                scan.return_value = contextlib.nullcontext(unexpected_entries())
                self.assertEqual(check_rule(self.folder, rule_id, "video", "photo", " ; ", " ; ",
                                            "Data", " ; ", FFPROBE, "Wide"), "OK")

    def test_empty_directory_check_stops_before_remaining_siblings(self):
        empty = self.folder / "empty"
        empty.mkdir()
        with os.scandir(self.folder) as entries:
            entry = next(entries)

        def first_only():
            yield entry
            self.fail("Check continued after finding an empty directory")

        with patch("folderconformer.pipeline.os.scandir") as scan:
            scan.side_effect = [contextlib.nullcontext(first_only()), contextlib.nullcontext(iter(()))]
            self.assertEqual(check_rule(self.folder, "remove_empty_dirs", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
            self.assertEqual(scan.call_count, 2)

    def test_empty_directory_check_keeps_nested_and_root_semantics(self):
        self.assertEqual(check_rule(self.folder, "remove_empty_dirs", *FOLDER_FILES, FFPROBE, "Wide"), "OK")
        leaf = self.folder / "parent" / "nested"
        leaf.mkdir(parents=True)
        self.assertEqual(check_rule(self.folder, "remove_empty_dirs", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        (leaf / "file.txt").write_text("content")
        self.assertEqual(check_rule(self.folder, "remove_empty_dirs", *FOLDER_FILES, FFPROBE, "Wide"), "OK")

    def test_rename_checks_stop_without_scanning_remaining_entries(self):
        for rule_id, alias, destination in (("rename_images", "images", "photo"),
                                           ("rename_videos", "videos", "video")):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                root.mkdir()

                def unexpected_entries():
                    self.fail("Missing destination already determines BAD")
                    yield

                with patch("folderconformer.pipeline.os.scandir", return_value=contextlib.nullcontext(unexpected_entries())):
                    self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
                (root / alias).mkdir()
                with os.scandir(root) as entries:
                    entry = next(entries)
                (root / destination).mkdir()

                def first_only():
                    yield entry
                    self.fail("Rename check continued after finding an alias")

                with patch("folderconformer.pipeline.os.scandir", return_value=contextlib.nullcontext(first_only())):
                    self.assertEqual(check_rule(root, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")

    def test_file_checks_preserve_container_extension_and_depth_rules(self):
        for rule_id, destination in (("video_extensions", "video"), ("photo_extensions", "photo"),
                                     ("data_extensions", "Data")):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                container = root / destination / "txt"
                (container / "nested").mkdir(parents=True)
                (container / "nested" / "deep.txt").write_text("ignored")
                (root / destination / "already.txt").write_text("already in destination")
                self.assertEqual(check_rule(root, rule_id, "video", "photo", "txt", "txt",
                                            "Data", "txt", FFPROBE, "Wide"), "OK")
                (container / "other.bin").write_text("other extension")
                expected = "OK" if rule_id == "data_extensions" else "BAD"
                self.assertEqual(check_rule(root, rule_id, "video", "photo", "txt", "txt",
                                            "Data", "txt", FFPROBE, "Wide"), expected)

    def test_landscape_checks_only_probe_first_destination_item(self):
        for rule_id, directory in (("landscape", "video"), ("landscape_images", "photo")):
            with self.subTest(rule=rule_id):
                target = self.folder / directory / "Wide"
                with patch("folderconformer.pipeline.is_landscape") as probe:
                    self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
                    target.mkdir(parents=True)
                    self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
                    probe.assert_not_called()
                for name in ("first.mp4", "second.mp4", "third.mp4"):
                    (target / name).write_text("unprobed")
                (target.parent / "outside.mp4").write_text("unprobed")
                with os.scandir(target) as entries:
                    first = Path(next(entries).path)
                for landscape, expected in ((True, "OK"), (False, "BAD")):
                    with patch("folderconformer.pipeline.is_landscape", return_value=landscape) as probe, \
                            patch("folderconformer.pipeline.os.scandir", wraps=os.scandir) as scan:
                        self.assertEqual(check_rule(self.folder, rule_id, *FOLDER_FILES, FFPROBE, "Wide"), expected)
                        probe.assert_called_once_with(first, FFPROBE)
                        self.assertEqual([call.args[0] for call in scan.call_args_list], [self.folder, target])

    def test_data_rule_moves_matching_files_and_preserves_scan_boundaries(self):
        for directory in ("CSV/deep", "Data/db", "nested"):
            (self.folder / directory).mkdir(parents=True)
        moved = ("report.CSV", "notes.txt", "CSV/table.csv", "Data/db/catalog.db")
        untouched = ("image.png", "CSV/other.png", "CSV/deep/nested.csv", "nested/note.txt", "Data/existing.txt")
        for name in (*moved, *untouched):
            (self.folder / name).write_text(name)
        self.assertEqual(check_rule(self.folder, "data_extensions", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        self.run_rules([{"id": "data_extensions", "enabled": True}])
        for name in moved:
            self.assertEqual((self.folder / "Data" / Path(name).name).read_text(), name)
            self.assertFalse((self.folder / name).exists())
        for name in untouched:
            self.assertEqual((self.folder / name).read_text(), name)
        self.assertEqual(check_rule(self.folder, "data_extensions", *FOLDER_FILES, FFPROBE, "Wide"), "OK")
        self.run_rules([{"id": "data_extensions", "enabled": True}])
        self.assertEqual(len(list((self.folder / "Data").glob("*.*"))), 5)

    def test_data_rule_respects_conflicts_and_extension_rule_order(self):
        for order in (("extension", "data_extensions"), ("data_extensions", "extension")):
            with self.subTest(order=order):
                root = self.folder / order[0]
                (root / "Data").mkdir(parents=True)
                (root / "Data/note.txt").write_text("existing")
                (root / "note.txt").write_text("incoming")
                rules = [{"id": name, "enabled": True} for name in order]
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *FOLDER_FILES)
                self.assertEqual((root / "Data/note.txt").read_text(), "existing")
                self.assertEqual(check_rule(root, "data_extensions", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *FOLDER_FILES, enumerate_conflicts=True)
                self.assertEqual((root / "Data/note_1.txt").read_text(), "incoming")
                self.assertEqual(check_rule(root, "data_extensions", *FOLDER_FILES, FFPROBE, "Wide"), "OK")

    def test_data_rule_custom_extensions_and_disabled_rule(self):
        (self.folder / "records.SQLITE").write_text("database")
        (self.folder / "notes.txt").write_text("notes")
        config = (*FOLDER_FILES[:4], "Records/", " .SQLITE; ;csv; ")
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "data_extensions", "enabled": False}], "Wide", FFPROBE, *config)
        self.assertTrue((self.folder / "records.SQLITE").is_file())
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "data_extensions", "enabled": True}], "Wide", FFPROBE, *config)
        self.assertEqual((self.folder / "Records/records.SQLITE").read_text(), "database")
        self.assertEqual((self.folder / "notes.txt").read_text(), "notes")

    def test_data_rule_does_not_rename_files_already_in_root_destination(self):
        (self.folder / "notes.txt").write_text("existing")
        (self.folder / "csv").mkdir()
        (self.folder / "csv/table.csv").write_text("table")
        config = (*FOLDER_FILES[:4], "./", "csv;db;txt;")
        rules = [{"id": "data_extensions", "enabled": True}]
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, rules, "Wide", FFPROBE, *config, enumerate_conflicts=True)
        self.assertEqual((self.folder / "notes.txt").read_text(), "existing")
        self.assertEqual((self.folder / "table.csv").read_text(), "table")
        self.assertFalse((self.folder / "notes_1.txt").exists())
        self.assertEqual(check_rule(self.folder, "data_extensions", *config, FFPROBE, "Wide"), "OK")

    def test_summary_counts_folder_changes_when_no_files_are_scanned(self):
        for name in ("Images", "Videos", "jpg", "mp4"):
            (self.folder / name).mkdir()
        rules = [{"id": rule_id, "enabled": True} for rule_id in (
            "rename_images", "rename_videos", "photo_extensions", "video_extensions", "extension",
        )]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            conform(self.folder, rules, "Landscape-FULL", FFPROBE, *FOLDER_FILES)
        lines = output.getvalue().splitlines()
        self.assertIn("[1/1] [F8] Renamed folder: Images \u2192 photo", lines)
        self.assertIn("[1/1] [N2] Renamed folder: Videos \u2192 video", lines)
        self.assertTrue((self.folder / "jpg").is_dir())
        self.assertTrue((self.folder / "mp4").is_dir())
        self.assertEqual([line for line in lines if line.startswith("Completed:")], [
            "Completed: 0 files processed, 0 files moved, 2 folders renamed.",
        ])

    def test_video_rule_flattens_only_root_and_direct_extension_containers(self):
        for name in ("MP4/deep", "video/mkv/deep", "other", "video/other"):
            (self.folder / name).mkdir(parents=True)
        for name in ("root.MP4", "MP4/one.mp4", "video/mkv/two.mkv", "MP4/captions.srt",
                     "MP4/deep/keep.mp4", "video/mkv/deep/keep.mkv", "other/keep.mp4",
                     "video/other/keep.mp4", "video/done.mp4", "keep.txt"):
            (self.folder / name).write_text(name)
        rules = [{"id": "video_extensions", "enabled": True}]
        self.assertEqual(len(video_files(self.folder, "video/", " .MP4; mkv; ")), 4)
        self.run_rules(rules)
        for name in ("root.MP4", "one.mp4", "two.mkv", "captions.srt"):
            self.assertTrue((self.folder / "video" / name).is_file())
        for name in ("MP4/deep/keep.mp4", "video/mkv/deep/keep.mkv", "other/keep.mp4",
                     "video/other/keep.mp4", "keep.txt"):
            self.assertEqual((self.folder / name).read_text(), name)
        self.assertEqual(video_files(self.folder, "video/", FOLDER_FILES[2]), [])
        self.run_rules(rules)
        self.assertTrue((self.folder / "MP4").is_dir())

    def test_video_conflicts_remain_bad_until_resolved(self):
        for name in ("mp4", "video/mp4"):
            (self.folder / name).mkdir(parents=True)
        for name in ("same.mp4", "mp4/same.mp4", "video/mp4/same.mp4", "video/same.mp4"):
            (self.folder / name).write_text(name)
        rules = [{"id": "video_extensions", "enabled": True}]
        self.run_rules(rules)
        self.assertEqual(len(video_files(self.folder, "video/", "mp4")), 3)
        self.assertEqual((self.folder / "video/same.mp4").read_text(), "video/same.mp4")
        self.run_rules(rules, enumerate_conflicts=True)
        self.assertEqual(video_files(self.folder, "video/", "mp4"), [])
        self.assertEqual({path.read_text() for path in (self.folder / "video").glob("*.mp4")},
                         {"same.mp4", "mp4/same.mp4", "video/mp4/same.mp4", "video/same.mp4"})

    def test_image_rule_flattens_only_root_and_direct_extension_containers(self):
        for name in ("JPG/deep", "photo/png/deep", "other", "photo/other"):
            (self.folder / name).mkdir(parents=True)
        for name in ("root.JPG", "JPG/one.jpg", "photo/png/two.png", "JPG/captions.srt",
                     "JPG/deep/keep.jpg", "photo/png/deep/keep.png", "other/keep.jpg",
                     "photo/other/keep.jpg", "photo/done.jpg", "keep.txt"):
            (self.folder / name).write_text(name)
        rules = [{"id": "photo_extensions", "enabled": True}]
        self.assertEqual(len(image_files(self.folder, "photo/", " .JPG; png; ")), 4)
        self.run_rules(rules)
        for name in ("root.JPG", "one.jpg", "two.png", "captions.srt"):
            self.assertTrue((self.folder / "photo" / name).is_file())
        for name in ("JPG/deep/keep.jpg", "photo/png/deep/keep.png", "other/keep.jpg",
                     "photo/other/keep.jpg", "keep.txt"):
            self.assertEqual((self.folder / name).read_text(), name)
        self.assertEqual(image_files(self.folder, "photo/", FOLDER_FILES[3]), [])
        self.run_rules(rules)
        self.assertTrue((self.folder / "JPG").is_dir())

    def test_image_conflicts_remain_bad_until_resolved(self):
        for name in ("jpg", "photo/jpg"):
            (self.folder / name).mkdir(parents=True)
        for name in ("same.jpg", "jpg/same.jpg", "photo/jpg/same.jpg", "photo/same.jpg"):
            (self.folder / name).write_text(name)
        rules = [{"id": "photo_extensions", "enabled": True}]
        self.run_rules(rules)
        self.assertEqual(len(image_files(self.folder, "photo/", "jpg")), 3)
        self.assertEqual((self.folder / "photo/same.jpg").read_text(), "photo/same.jpg")
        self.run_rules(rules, enumerate_conflicts=True)
        self.assertEqual(image_files(self.folder, "photo/", "jpg"), [])
        self.assertEqual({path.read_text() for path in (self.folder / "photo").glob("*.jpg")},
                         {"same.jpg", "jpg/same.jpg", "photo/jpg/same.jpg", "photo/same.jpg"})

    def test_empty_directory_rule_removes_nested_empty_trees_only(self):
        (self.folder / "empty/deep/leaf").mkdir(parents=True)
        (self.folder / "kept/empty").mkdir(parents=True)
        (self.folder / "kept/data.txt").write_text("keep")
        self.assertTrue(list(empty_directories(self.folder)))
        self.run_rules([{"id": "remove_empty_dirs", "enabled": True}])
        self.assertEqual(list(empty_directories(self.folder)), [])
        self.assertFalse((self.folder / "empty").exists())
        self.assertFalse((self.folder / "kept/empty").exists())
        self.assertEqual((self.folder / "kept/data.txt").read_text(), "keep")
        self.assertTrue(self.folder.is_dir())

    def test_summary_counts_file_moves_and_folder_moves(self):
        (self.folder / "picture.jpg").write_text("picture")
        (self.folder / "note.txt").write_text("note")
        rules = [{"id": "extension", "enabled": True}, {"id": "photo_extensions", "enabled": True}]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            conform(self.folder, rules, "Landscape-FULL", FFPROBE, *FOLDER_FILES)
        self.assertEqual(output.getvalue().splitlines()[-1],
                         "Completed: 3 files processed, 3 files moved, 0 folders renamed.")

    def test_folder_renames_are_case_insensitive_and_exact(self):
        for original, expected, rule_id in (
            ("ImAgE", "photo", "rename_images"), ("IMAGES", "photo", "rename_images"),
            ("ViDeO", "video", "rename_videos"), ("VIDEOS", "video", "rename_videos"),
            ("PiCs", "photo", "rename_images"), ("ViDs", "video", "rename_videos"),
        ):
            with self.subTest(original=original):
                source = self.folder / original
                (source / "nested").mkdir(parents=True)
                (source / "nested/keep.txt").write_text("kept")
                (self.folder / "images-backup").mkdir(exist_ok=True)
                self.run_rules([{"id": rule_id, "enabled": True}])
                target = self.folder / expected
                self.assertEqual((target / "nested/keep.txt").read_text(), "kept")
                self.assertEqual(target.name, next(p.name for p in self.folder.iterdir() if p.name.lower() == expected))
                (target / "nested/keep.txt").unlink()
                (target / "nested").rmdir()
                target.rmdir()
        self.assertTrue((self.folder / "images-backup").is_dir())

    def test_new_folder_aliases_match_only_whole_names_at_the_root(self):
        config = ("Footage", "Stills", "mp4", "png", "Data", "csv")
        for rule, destination, aliases in (
            ("rename_images", "Stills", ("ImG", "Imgs", "Pic", "Picture", "Pictures", "Photo", "Photos")),
            ("rename_videos", "Footage", ("ViD", "Movie", "Movies", "Clip", "Clips")),
        ):
            target = self.folder / destination
            target.mkdir()
            for alias in aliases:
                with self.subTest(alias=alias):
                    source = self.folder / alias
                    backup = self.folder / (alias + "-backup")
                    nested = self.folder / "unrelated" / alias
                    backup.mkdir()
                    nested.mkdir(parents=True)
                    self.assertEqual(check_rule(self.folder, rule, *config, FFPROBE, "Wide"), "OK")
                    source.mkdir()
                    (source / f"{alias}.txt").write_text(alias)
                    self.assertEqual(check_rule(self.folder, rule, *config, FFPROBE, "Wide"), "BAD")
                    with contextlib.redirect_stdout(io.StringIO()):
                        conform(self.folder, [{"id": rule, "enabled": True}], "Wide", FFPROBE, *config)
                    self.assertEqual((target / f"{alias}.txt").read_text(), alias)
                    self.assertFalse(source.exists())
                    self.assertTrue(backup.is_dir())
                    self.assertTrue(nested.is_dir())
                    self.assertEqual(check_rule(self.folder, rule, *config, FFPROBE, "Wide"), "OK")

    def test_extension_folders_move_with_contents(self):
        photos = ("JPG", "jpeg", "png", "webp", "heic")
        videos = ("MP4", "ts", "m4v", "wmv", "avi", "mov", "mkv", "webm", "mpg", "mpeg",
                  "mts", "m2ts", "m2v", "vob", "flv", "3gp", "3g2", "ogv", "asf")
        for name in (*photos, *videos, "gif", "txt"):
            (self.folder / name / "nested").mkdir(parents=True)
            (self.folder / name / "nested/keep.txt").write_text(name)
        (self.folder / "jpg.txt").write_text("file")
        rules = [{"id": "photo_extensions", "enabled": True}, {"id": "video_extensions", "enabled": True}]
        self.run_rules(rules)
        self.run_rules(rules)
        for destination, names in (("", photos), ("", videos), ("", ("gif", "txt"))):
            for name in names:
                self.assertEqual((self.folder / destination / name / "nested/keep.txt").read_text(), name)
        self.assertEqual((self.folder / "jpg.txt").read_text(), "file")

    def test_folder_rules_follow_file_rule_order(self):
        (self.folder / "first.JPG").write_text("first")
        rules = [{"id": "extension", "enabled": True}, {"id": "photo_extensions", "enabled": True}]
        self.run_rules(rules)
        self.assertEqual((self.folder / "photo/first.JPG").read_text(), "first")
        (self.folder / "second.PNG").write_text("second")
        self.run_rules(list(reversed(rules)))
        self.assertEqual((self.folder / "photo/second.PNG").read_text(), "second")

    def test_configured_folders_and_extensions_replace_defaults(self):
        for name in ("Images", "Videos", "GIF", "mxf", "jpg", "mp4"):
            (self.folder / name).mkdir()
            (self.folder / name / "keep.txt").write_text(name)
        rules = [{"id": rule_id, "enabled": True} for rule_id in (
            "rename_images", "rename_videos", "photo_extensions", "video_extensions",
        )]
        with contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, rules, "Wide", FFPROBE, "Clips/", "Pictures/", " .MXF; ", " GIF; ", "Data/", "csv;db;txt;")
            conform(self.folder, rules, "Wide", FFPROBE, "Clips/", "Pictures/", " .MXF; ", " GIF; ", "Data/", "csv;db;txt;")
        for path, content in (("Pictures/keep.txt", "Images"), ("Clips/keep.txt", "Videos"),
                              ("GIF/keep.txt", "GIF"), ("mxf/keep.txt", "mxf"),
                              ("jpg/keep.txt", "jpg"), ("mp4/keep.txt", "mp4")):
            self.assertEqual((self.folder / path).read_text(), content)

    def test_folder_rules_ignore_nested_folders_and_disabled_rules(self):
        (self.folder / "nested/IMAGES/PNG").mkdir(parents=True)
        (self.folder / "nested/IMAGES/PNG/item.txt").write_text("content")
        rules = [{"id": "rename_images", "enabled": True}, {"id": "photo_extensions", "enabled": True}]
        self.run_rules(rules)
        self.assertTrue((self.folder / "nested/IMAGES/PNG/item.txt").is_file())
        self.run_rules([{"id": rule["id"], "enabled": False} for rule in rules])
        self.assertTrue((self.folder / "nested/IMAGES/PNG/item.txt").is_file())
        self.run_rules(rules)
        self.assertEqual((self.folder / "nested/IMAGES/PNG/item.txt").read_text(), "content")

    def test_existing_destination_merges_source_contents(self):
        (self.folder / "images").mkdir()
        (self.folder / "images/incoming.txt").write_text("incoming")
        (self.folder / "photo").mkdir()
        (self.folder / "photo/existing.txt").write_text("existing")
        self.run_rules([{"id": "rename_images", "enabled": True}])
        self.assertFalse((self.folder / "images").exists())
        self.assertEqual((self.folder / "photo/incoming.txt").read_text(), "incoming")
        self.assertEqual((self.folder / "photo/existing.txt").read_text(), "existing")

    def test_single_media_folders_create_merge_and_preserve_conflicts(self):
        for rule_id, aliases, destination in (("rename_images", ("image", "IMAGES"), "Pictures"),
                                             ("rename_videos", ("video", "VIDEOS"), "Clips")):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                root.mkdir()
                rules = [{"id": rule_id, "enabled": True}]
                config = ("Clips/", "Pictures/", "mp4", "png", "Data/", "csv;db;txt;")
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "BAD")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *config)
                target = root / destination
                self.assertTrue(target.is_dir())
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "OK")
                (target / "shared").mkdir()
                (target / "shared/same.txt").write_text("existing")
                for alias in aliases:
                    (root / alias / "shared").mkdir(parents=True)
                    (root / alias / "shared/same.txt").write_text(alias)
                    (root / alias / f"{alias}.txt").write_text(alias)
                (root / "unrelated" / aliases[0]).mkdir(parents=True)
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *config)
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "BAD")
                self.assertEqual((target / "shared/same.txt").read_text(), "existing")
                for alias in aliases:
                    self.assertEqual((target / f"{alias}.txt").read_text(), alias)
                    self.assertEqual((root / alias / "shared/same.txt").read_text(), alias)
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *config, enumerate_conflicts=True)
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "OK")
                self.assertEqual({path.read_text() for path in (target / "shared").iterdir()},
                                 {"existing", *aliases})
                for alias in aliases:
                    self.assertFalse((root / alias).exists())
                self.assertTrue((root / "unrelated" / aliases[0]).is_dir())
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, rules, "Wide", FFPROBE, *config, enumerate_conflicts=True)
                self.assertEqual(len(list((target / "shared").iterdir())), 3)

    def test_single_media_folders_merge_both_aliases_into_missing_destination(self):
        for rule_id, aliases, destination in (("rename_images", ("image", "images"), "photo"),
                                             ("rename_videos", ("video", "videos"), "clips")):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                for alias in aliases:
                    (root / alias / "nested").mkdir(parents=True)
                    (root / alias / "nested" / f"{alias}.txt").write_text(alias)
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            "clips", "photo", "mp4", "png", "Data/", "csv;db;txt;")
                for alias in aliases:
                    self.assertFalse((root / alias).exists())
                    self.assertEqual((root / destination / "nested" / f"{alias}.txt").read_text(), alias)
                self.assertEqual(check_rule(root, rule_id, "clips", "photo", "mp4", "png", "Data/", "csv;db;txt;", FFPROBE, "Wide"), "OK")

    def test_case_only_destination_rename_with_another_alias_to_merge(self):
        for rule_id, aliases, destination in (("rename_images", ("image", "images"), "IMAGES"),
                                             ("rename_videos", ("video", "videos"), "VIDEOS")):
            with self.subTest(rule=rule_id):
                root = self.folder / rule_id
                for alias in aliases:
                    (root / alias).mkdir(parents=True)
                    (root / alias / f"{alias}.txt").write_text(alias)
                config = ("VIDEOS", "IMAGES", "mp4", "png", "Data/", "csv;db;txt;")
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "BAD")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(root, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE, *config)
                self.assertEqual([path.name for path in root.iterdir()], [destination])
                self.assertEqual({path.read_text() for path in (root / destination).iterdir()}, set(aliases))
                self.assertEqual(check_rule(root, rule_id, *config, FFPROBE, "Wide"), "OK")

    def test_merge_file_directory_conflicts_skip_or_enumerate_without_loss(self):
        (self.folder / "images/folder.txt").mkdir(parents=True)
        (self.folder / "images/folder.txt/child.txt").write_text("nested source")
        (self.folder / "images/file.txt").write_text("source")
        (self.folder / "photo/file.txt").mkdir(parents=True)
        (self.folder / "photo/file.txt/child.txt").write_text("nested destination")
        (self.folder / "photo/folder.txt").write_text("destination")
        rules = [{"id": "rename_images", "enabled": True}]
        self.run_rules(rules)
        self.assertEqual(check_rule(self.folder, "rename_images", *FOLDER_FILES, FFPROBE, "Wide"), "BAD")
        self.assertEqual((self.folder / "images/folder.txt/child.txt").read_text(), "nested source")
        self.assertEqual((self.folder / "images/file.txt").read_text(), "source")
        self.run_rules(rules, enumerate_conflicts=True)
        self.assertEqual((self.folder / "photo/folder.txt_1/child.txt").read_text(), "nested source")
        self.assertEqual((self.folder / "photo/file_1.txt").read_text(), "source")
        self.assertEqual((self.folder / "photo/file.txt/child.txt").read_text(), "nested destination")
        self.assertEqual((self.folder / "photo/folder.txt").read_text(), "destination")
        self.assertEqual(check_rule(self.folder, "rename_images", *FOLDER_FILES, FFPROBE, "Wide"), "OK")

    def test_merge_stops_without_removing_unmoved_source_contents(self):
        (self.folder / "images").mkdir()
        (self.folder / "photo").mkdir()
        (self.folder / "images/a.txt").write_text("a")
        (self.folder / "images/b.txt").write_text("b")
        control = RunControl()
        with patch("sys.stdin", io.StringIO("continue\ncontinue\nstop\n")), contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "rename_images", "enabled": True}], "Wide", FFPROBE,
                    *FOLDER_FILES, control=control)
        self.assertTrue(control.stopped)
        self.assertEqual((self.folder / "photo/a.txt").read_text(), "a")
        self.assertEqual((self.folder / "images/b.txt").read_text(), "b")

    def test_extension_only_processes_input_root(self):
        (self.folder / "nested/deep").mkdir(parents=True)
        (self.folder / "root.txt").write_text("root")
        (self.folder / "nested/deep/child.txt").write_text("child")
        self.run_rules([{"id": "extension", "enabled": True}])
        self.assertTrue((self.folder / "txt/root.txt").is_file())
        self.assertEqual((self.folder / "nested/deep/child.txt").read_text(), "child")

    def test_root_extensions_and_repeat_run_preserve_nested_files(self):
        (self.folder / "nested/日本語/deep").mkdir(parents=True)
        (self.folder / "nested/日本語/deep/é.TXT").write_text("nested")
        (self.folder / "root.txt").write_text("root")
        rules = [{"id": "extension", "enabled": True}]
        self.run_rules(rules)
        self.assertEqual((self.folder / "nested/日本語/deep/é.TXT").read_text(), "nested")
        self.assertEqual((self.folder / "txt/root.txt").read_text(), "root")
        self.run_rules(rules)
        self.assertEqual(sorted(path.relative_to(self.folder).as_posix() for path in self.folder.rglob("*") if path.is_file()),
                         ["nested/日本語/deep/é.TXT", "txt/root.txt"])

    def test_landscape_rules_use_only_configured_media_folder_direct_files(self):
        for rule_id, directory, suffix, other_suffix in (("landscape", "Clips", "mp4", "png"),
                                                       ("landscape_images", "Pictures", "png", "mp4")):
            with self.subTest(rule=rule_id):
                (self.folder / directory / "nested").mkdir(parents=True)
                for name, size in (("wide", "80x40"), ("square", "40x40"), ("portrait", "40x80")):
                    self.media(f"{directory}/{name}.{suffix}", size)
                self.media(f"{directory}/nested/deep.{suffix}")
                self.media(f"root.{suffix}")
                (self.folder / directory / f"other.{other_suffix}").write_text("not matching media")
                with contextlib.redirect_stdout(io.StringIO()):
                    conform(self.folder, [{"id": rule_id, "enabled": True}], "Wide", FFPROBE,
                            "Clips/", "Pictures/", " .MP4; ", " .PNG; ", "Data/", "csv;db;txt;")
                for name in ("wide", "square"):
                    self.assertTrue((self.folder / directory / "Wide" / f"{name}.{suffix}").is_file())
                for name in (f"portrait.{suffix}", f"nested/deep.{suffix}", f"other.{other_suffix}"):
                    self.assertTrue((self.folder / directory / name).is_file())
                self.assertTrue((self.folder / f"root.{suffix}").is_file())

    def test_landscape_rules_respect_conflict_settings_and_repeat_run(self):
        for rule_id, directory, suffix in (("landscape", "video", "mp4"), ("landscape_images", "photo", "png")):
            with self.subTest(rule=rule_id):
                (self.folder / directory / "Landscape-FULL").mkdir(parents=True)
                self.media(f"{directory}/wide.{suffix}")
                target = self.folder / directory / "Landscape-FULL" / f"wide.{suffix}"
                target.write_bytes(b"existing")
                rules = [{"id": rule_id, "enabled": True}]
                self.run_rules(rules)
                self.assertTrue((self.folder / directory / f"wide.{suffix}").is_file())
                self.assertEqual(target.read_bytes(), b"existing")
                self.run_rules(rules, enumerate_conflicts=True)
                self.assertTrue((target.parent / f"wide_1.{suffix}").is_file())
                self.run_rules(rules, enumerate_conflicts=True)
                self.assertFalse((target.parent / f"wide_2.{suffix}").exists())

    def test_disabled_rules_do_not_flatten_files(self):
        (self.folder / "nested").mkdir()
        source = self.folder / "nested/note.txt"
        source.write_text("untouched")
        self.run_rules([{"id": "landscape", "enabled": False}, {"id": "extension", "enabled": False}])
        self.assertEqual(source.read_text(), "untouched")
        self.assertFalse((self.folder / "note.txt").exists())

    def test_extension_ignores_duplicate_names_in_subdirectories(self):
        for name in ("a", "b"):
            (self.folder / name).mkdir()
            (self.folder / name / "note.txt").write_text(name)
        self.run_rules([{"id": "extension", "enabled": True}])
        self.assertEqual((self.folder / "a/note.txt").read_text(), "a")
        self.assertFalse((self.folder / "txt").exists())
        self.assertEqual((self.folder / "b/note.txt").read_text(), "b")

    def test_landscape_and_extension_have_independent_scopes_in_either_order(self):
        (self.folder / "video").mkdir()
        (self.folder / "photo").mkdir()
        rules = [{"id": name, "enabled": True} for name in ("landscape", "landscape_images", "extension")]
        self.media("video/first.mp4")
        self.media("photo/first.png")
        (self.folder / "first.txt").write_text("first")
        self.run_rules(rules)
        self.media("video/second.mp4")
        self.media("photo/second.png")
        (self.folder / "second.txt").write_text("second")
        self.run_rules(list(reversed(rules)))
        for name in ("first", "second"):
            self.assertTrue((self.folder / f"video/Landscape-FULL/{name}.mp4").is_file())
            self.assertTrue((self.folder / f"photo/Landscape-FULL/{name}.png").is_file())
            self.assertEqual((self.folder / f"txt/{name}.txt").read_text(), name)

    def test_disabled_rules_and_existing_folders(self):
        self.media("landscape.PNG")
        (self.folder / "readme").write_text("text")
        (self.folder / "png").mkdir()
        (self.folder / "png/existing.txt").write_text("untouched")
        self.run_rules([{"id": "landscape", "enabled": False}, {"id": "extension", "enabled": True}])
        self.assertTrue((self.folder / "png/landscape.PNG").is_file())
        self.assertTrue((self.folder / "no-extension/readme").is_file())
        self.assertEqual((self.folder / "png/existing.txt").read_text(), "untouched")

    def test_collision_skips_without_overwrite_and_continues(self):
        (self.folder / "txt").mkdir()
        (self.folder / "txt/note.txt").write_text("original")
        (self.folder / "note.txt").write_text("incoming")
        (self.folder / "other.txt").write_text("other")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            conform(self.folder, [{"id": "extension", "enabled": True}], "Wide", FFPROBE, *FOLDER_FILES)
        self.assertEqual((self.folder / "txt/note.txt").read_text(), "original")
        self.assertEqual((self.folder / "note.txt").read_text(), "incoming")
        self.assertEqual((self.folder / "txt/other.txt").read_text(), "other")
        self.assertIn("Skipped name conflict: note.txt", output.getvalue())
        self.assertIn("Completed: 2 files processed, 1 files moved", output.getvalue())

    def test_conflicts_enumerate_preserving_suffix_and_existing_destinations(self):
        for name, destination in (("note.TXT", "txt"), ("日本語", "no-extension"), ("archive.tar.gz", "gz")):
            with self.subTest(name=name):
                target = self.folder / destination
                target.mkdir()
                (target / name).write_text("original")
                source = self.folder / name
                source.write_text("incoming")
                (target / f"{source.stem}_1{source.suffix}").write_text("occupied")
                (target / f"{source.stem}_2{source.suffix}").mkdir()
                self.run_rules([{"id": "extension", "enabled": True}], enumerate_conflicts=True)
                self.assertEqual((target / name).read_text(), "original")
                self.assertEqual((target / f"{source.stem}_1{source.suffix}").read_text(), "occupied")
                self.assertTrue((target / f"{source.stem}_2{source.suffix}").is_dir())
                self.assertEqual((target / f"{source.stem}_3{source.suffix}").read_text(), "incoming")
                self.assertFalse(source.exists())

    def test_extension_conflict_resolution_does_not_scan_nested_files(self):
        for name in ("a", "b", "c"):
            (self.folder / name).mkdir()
            (self.folder / name / "note.txt").write_text(name)
        rules = [{"id": "extension", "enabled": True}]
        self.run_rules(rules, enumerate_conflicts=True)
        self.run_rules(rules, enumerate_conflicts=True)
        self.assertFalse((self.folder / "txt").exists())
        for name in ("a", "b", "c"):
            self.assertEqual((self.folder / name / "note.txt").read_text(), name)

    def test_corrupt_media_is_skipped_and_batch_continues(self):
        (self.folder / "photo").mkdir()
        self.media("photo/a_wide.png")
        (self.folder / "photo/bad.png").write_bytes(b"invalid")
        self.media("photo/z_wide.png")
        self.run_rules([{"id": "landscape_images", "enabled": True}])
        self.assertEqual((self.folder / "photo/bad.png").read_bytes(), b"invalid")
        for name in ("a_wide.png", "z_wide.png"):
            self.assertTrue((self.folder / "photo/Landscape-FULL" / name).is_file())
            self.assertFalse((self.folder / "photo" / name).exists())

    def test_display_aspect_ratio_and_rotation(self):
        anamorphic = self.media("anamorphic.mp4", "40x80", "-vf", "setsar=4/1")
        self.assertTrue(is_landscape(anamorphic, FFPROBE))
        wide = self.media("wide.mp4")
        rotated = self.folder / "rotated.mp4"
        subprocess.run([str(FFMPEG), "-v", "error", "-display_rotation", "90", "-i", str(wide), "-c", "copy", str(rotated)], check=True)
        self.assertFalse(is_landscape(rotated, FFPROBE))

    def test_worker_handles_unicode_folder(self):
        folder = self.folder / "日本語 é"
        folder.mkdir()
        (folder / "é.txt").write_text("preserved")
        result = subprocess.run([sys.executable, str(ROOT / "main.py"), "--worker", str(folder),
                                 json.dumps([{"id": "extension", "enabled": True}]), "Landscape-FULL", *FOLDER_FILES, "with-music", '[["/m/04rlf",0.5],["/m/015lz1",0.5],["/m/02fxyj",0.5]]', ".forceGallery", json.dumps(DEFAULT_WORKER_THREADS), ".forceGallery;folder.jpg;folder.png;folder.jpeg;",
                                 DEFAULT_IMAGE_FOLDER_ALIASES, DEFAULT_VIDEO_FOLDER_ALIASES],
                                check=True, capture_output=True, encoding="utf-8",
                                env=__import__("os").environ | {"PYTHONIOENCODING": "utf-8"})
        self.assertIn("Completed", result.stdout)
        self.assertEqual((folder / "txt/é.txt").read_text(), "preserved")

    def test_worker_conflict_option_skips_or_enumerates(self):
        for enumerate_conflicts in (False, True):
            with self.subTest(enumerate_conflicts=enumerate_conflicts):
                folder = self.folder / str(enumerate_conflicts)
                (folder / "txt").mkdir(parents=True)
                (folder / "txt/note.txt").write_text("original")
                (folder / "note.txt").write_text("incoming")
                arguments = [sys.executable, str(ROOT / "main.py"), "--worker", str(folder),
                             json.dumps([{"id": "extension", "enabled": True}]), "Wide", *FOLDER_FILES, "with-music", '[["/m/04rlf",0.5],["/m/015lz1",0.5],["/m/02fxyj",0.5]]', ".forceGallery", json.dumps(DEFAULT_WORKER_THREADS), ".forceGallery;folder.jpg;folder.png;folder.jpeg;",
                             DEFAULT_IMAGE_FOLDER_ALIASES, DEFAULT_VIDEO_FOLDER_ALIASES]
                if enumerate_conflicts:
                    arguments.append("--enumerate-conflicts")
                result = subprocess.run(arguments, check=True, capture_output=True, encoding="utf-8")
                self.assertIn("Completed", result.stdout)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual((folder / "txt/note.txt").read_text(), "original")
                incoming = folder / "txt/note_1.txt" if enumerate_conflicts else folder / "note.txt"
                self.assertEqual(incoming.read_text(), "incoming")

    def test_stop_after_file_rules_preserves_later_files(self):
        (self.folder / "a.txt").write_text("a")
        (self.folder / "b.txt").write_text("b")
        control = RunControl()
        with patch("sys.stdin", io.StringIO("continue\nstop\n")), contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, [{"id": "extension", "enabled": True}], "Wide", FFPROBE,
                    *FOLDER_FILES, control=control)
        self.assertTrue(control.stopped)
        self.assertTrue((self.folder / "txt/a.txt").is_file())
        self.assertTrue((self.folder / "b.txt").is_file())

    def test_stop_between_folder_rules(self):
        (self.folder / "Images").mkdir()
        (self.folder / "Videos").mkdir()
        control = RunControl()
        rules = [{"id": name, "enabled": True} for name in ("rename_images", "rename_videos")]
        with patch("sys.stdin", io.StringIO("continue\nstop\n")), contextlib.redirect_stdout(io.StringIO()):
            conform(self.folder, rules, "Wide", FFPROBE, *FOLDER_FILES, control=control)
        self.assertTrue(control.stopped)
        self.assertTrue((self.folder / "photo").is_dir())
        self.assertTrue((self.folder / "Videos").is_dir())
