import codecs
import ctypes
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import PropertyMock, patch

import qt_themes
from PySide6.QtCore import Q_ARG, QEvent, QMetaObject, QObject, QPointF, QProcess, Qt, QTimer, QUrl
from PySide6.QtGui import QKeyEvent, QPalette
from PySide6.QtQml import QQmlApplicationEngine, QQmlProperty
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QLabel, QPushButton

from folderconformer.app import Controller, MainWindow, StandardIconProvider


APP = QApplication.instance() or QApplication([])


class DockingTests(unittest.TestCase):
    def test_view_theme_apply_close_and_system_default(self):
        original = APP.palette()
        self.addCleanup(APP.setPalette, original)
        self.host.apply_theme(self.controller.theme)
        settings_action = self.quick.findChild(QObject, "settingsMenu")
        QMetaObject.invokeMethod(settings_action, "triggered")
        settings = self.quick.findChild(QObject, "settingsDialog")
        settings.close()
        view = self.host.menuBar().actions()[1].menu()
        action = next(a for a in view.actions() if a.text().replace("&", "") == "Theme…")
        action.trigger()
        dialog = APP.activeModalWidget()
        selector = dialog.findChild(QComboBox)
        buttons = dialog.findChild(QDialogButtonBox)
        self.assertEqual(selector.currentText(), "blender")
        self.assertEqual(selector.itemText(0), "System default")
        self.assertEqual([selector.itemText(i) for i in range(1, selector.count())],
                         sorted(qt_themes.get_themes(), key=str.casefold))
        for name in ("github_light", "nord"):
            before = APP.palette()
            selector.setCurrentText(name)
            self.assertEqual(APP.palette(), before)
            self.assertNotEqual(Controller().theme, name)
            buttons.button(QDialogButtonBox.StandardButton.Apply).click()
            APP.processEvents()
            self.assertTrue(dialog.isVisible())
            expected = QPalette(original)
            qt_themes.update_palette(expected, qt_themes.get_themes()[name])
            color = expected.window().color()
            self.assertEqual(self.host.audio_dock.palette().window().color(), color)
            self.assertEqual(dialog.palette().window().color(), color)
            for surface in (self.quick, self.host.preview.rootObject()):
                self.assertEqual(QQmlProperty.read(surface, "palette.window"), color)
            self.assertEqual(Controller().theme, name)
        saved = subprocess.run(
            [sys.executable, "-c",
             "from PySide6.QtCore import QSettings; import sys; "
             "print(QSettings(sys.argv[1], QSettings.Format.IniFormat).value('appearance/theme'))",
             self.controller.settings.fileName()], capture_output=True, text=True, check=True)
        self.assertEqual(saved.stdout.strip(), "nord")
        selector.setCurrentIndex(0)
        buttons.button(QDialogButtonBox.StandardButton.Close).click()
        self.assertFalse(dialog.isVisible())
        self.assertEqual(Controller().theme, "nord")
        self.assertEqual(APP.palette().window().color(), color)
        QMetaObject.invokeMethod(settings_action, "triggered")
        self.assertEqual(QQmlProperty.read(settings, "palette.window"), color)
        settings.close()
        action.trigger()
        dialog = APP.activeModalWidget()
        selector = dialog.findChild(QComboBox)
        self.assertEqual(selector.currentText(), "nord")
        selector.setCurrentIndex(0)
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Apply).click()
        self.assertEqual(Controller().theme, "")
        self.assertEqual(APP.palette().window().color(), original.window().color())
        self.assertEqual(QQmlProperty.read(self.quick, "palette.window"), original.window().color())
        dialog.close()

    def test_completion_dialog_owned_and_centered_on_host(self):
        self.controller.rulesCompleted.emit()
        QTest.qWait(100)
        dialog = self.quick.findChild(QObject, "conformingCompleteDialog")
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.transientParent(), self.host.windowHandle())
        if sys.platform == "win32":
            user32 = ctypes.windll.user32
            hwnd = ctypes.c_void_p(dialog.winId())
            self.assertEqual(user32.GetWindow(hwnd, 4), int(self.host.winId()))  # GW_OWNER
            self.assertFalse(user32.GetWindowLongW(hwnd, -20) & 0x40000)  # WS_EX_APPWINDOW
        self.assertEqual(dialog.modality(), Qt.WindowModality.WindowModal)
        self.assertLessEqual((dialog.geometry().center() - self.host.geometry().center()).manhattanLength(), 2)
        dialog.close()
        self.host.move(40, 55)
        self.controller.rulesCompleted.emit()
        QTest.qWait(100)
        self.assertLessEqual((dialog.geometry().center() - self.host.geometry().center()).manhattanLength(), 2)

    def test_open_folder_and_quit_on_completion(self):
        self.controller.folder = str(Path(self.controller.settings.fileName()).parent)
        checkbox = self.quick.findChild(QObject, "openFolderAndQuitOnCompletion")
        cancel = self.quick.findChild(QObject, "cancelProcessing")
        self.assertEqual(checkbox.parentItem(), cancel.parentItem())
        self.assertGreater(checkbox.x(), cancel.x())
        self.assertFalse(checkbox.property("checked"))
        QMetaObject.invokeMethod(checkbox, "click")
        self.assertTrue(Controller().openFolderAndQuitOnCompletion)
        QMetaObject.invokeMethod(checkbox, "click")
        self.assertFalse(Controller().openFolderAndQuitOnCompletion)
        QMetaObject.invokeMethod(checkbox, "click")
        self.controller._all_rules = True
        self.controller._kind = "conform"
        self.controller.decoder = codecs.getincrementaldecoder("utf-8")()
        self.controller.pending = ""
        normal = QProcess.ExitStatus.NormalExit
        with patch("folderconformer.app.QDesktopServices.openUrl") as opened, patch.object(self.controller, "read_output"):
            for state, code, status in [("stopping", 2, normal), ("stopping", 0, normal),
                                        ("cancelling", 0, normal), ("", 1, normal),
                                        ("", 0, QProcess.ExitStatus.CrashExit)]:
                self.controller._run_state = state
                self.controller.finished(code, status)
                opened.assert_not_called()
                self.assertTrue(self.host.isVisible())
            self.controller.finished(0, normal)
            opened.assert_called_once_with(QUrl.fromLocalFile(self.controller.folder))
            self.assertFalse(self.host.isVisible())
            self.assertIsNone(self.quick.findChild(QObject, "conformingCompleteDialog"))

    def test_performance_dock_threads_persist_disable_and_reset(self):
        dock = self.host.performance_dock
        self.assertEqual(dock.windowTitle(), "Performance")
        self.assertEqual(self.host.preview_dock.windowTitle(), "Conformant Folder")
        self.assertEqual(self.host.preview_dock.toolTip(), "Preview")
        self.assertTrue(all("(" not in label.text() for label in dock.findChildren(QLabel)))
        self.assertFalse(any("Rules and file changes" in label.text() for label in dock.findChildren(QLabel)))
        self.assertIn("Each music thread loads its own model", self.host.thread_fields["music_videos"].toolTip())
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.LeftDockWidgetArea)
        for worker, field in self.host.thread_fields.items():
            self.assertEqual(field.value(), 1)
            field.setValue(3)
            self.assertEqual(Controller().workerThreads[worker], 3)
        self.controller.setWorkerThreads("landscape", 2)
        self.assertEqual(self.host.thread_fields["landscape"].value(), 2)
        self.controller.updates._busy = True
        self.controller.updates.changed.emit()
        self.assertFalse(dock.widget().isEnabled())
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        with patch.object(Controller, "running", new_callable=PropertyMock, return_value=True):
            self.controller.runningChanged.emit()
            self.assertFalse(dock.widget().isEnabled())
        self.controller.runningChanged.emit()
        self.assertTrue(dock.widget().isEnabled())
        dock.setFloating(True)
        dock.close()
        menu = self.quick.findChild(QObject, "performanceMenu")
        self.assertFalse(menu.property("checked"))
        QMetaObject.invokeMethod(menu, "triggered")
        self.assertTrue(dock.isVisible())
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "resetLayoutMenu"), "triggered")
        self.assertFalse(dock.isFloating())
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.LeftDockWidgetArea)
        dock.setFloating(True)
        self.host.close()
        self.assertFalse(dock.isVisible())

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.enterContext(patch("folderconformer.app.user_config_path", return_value=Path(temporary.name)))
        self.controller = Controller()
        self.engine = QQmlApplicationEngine()
        self.engine.addImageProvider("standard", StandardIconProvider())
        self.messages = []
        self.engine.warnings.connect(lambda warnings: self.messages.extend(warning.toString() for warning in warnings))
        self.engine.setInitialProperties({"controller": self.controller, "visible": False})
        self.engine.load(QUrl.fromLocalFile(str(Path(__file__).resolve().parent.parent / "folderconformer/qml/Main.qml")))
        self.quick = self.engine.rootObjects()[0]
        self.host = MainWindow(self.controller, self.quick)
        self.host.show()
        QTest.qWait(100)

    def tearDown(self):
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        self.host.close()
        self.host.destroy()
        self.host.deleteLater()
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.engine.deleteLater()
        APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.assertEqual(self.messages, [])

    def file_settings(self):
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "settingsMenu"), "triggered")
        APP.processEvents()
        dialog = self.quick.findChild(QObject, "settingsDialog")
        QMetaObject.invokeMethod(dialog.findChild(QObject, "fileSettingsGroup"), "clicked")
        return dialog

    def setting_field(self, name):
        dialog = self.file_settings()
        pending = [dialog.contentItem()]
        while pending:
            item = pending.pop()
            if item.objectName() == name:
                return item
            pending.extend(item.childItems())
        self.fail(name)

    def edit_setting(self, name, value):
        field = self.setting_field(name)
        field.setProperty("text", value)
        QMetaObject.invokeMethod(field, "textEdited")
        self.quick.findChild(QObject, "settingsDialog").close()

    def test_input_dock_edits_browses_reopens_and_resets(self):
        dock = self.host.input_dock
        field = self.host.input_folder
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.TopDockWidgetArea)
        self.assertIsNone(self.quick.findChild(QObject, "inputFolder"))
        self.host.activateWindow()
        field.setFocus()
        value = r"C:\media\æ—¥æœ¬èªž Ã©"
        APP.sendEvent(field, QKeyEvent(QEvent.Type.KeyPress, 0, Qt.KeyboardModifier.NoModifier, value))
        self.assertEqual(self.controller.folder, value)
        self.assertEqual(Controller().folder, value)
        self.controller.folder = "C:/changed"
        self.assertEqual(field.text(), "C:/changed")
        field.setFocus()
        QTest.keyClick(field, Qt.Key.Key_Tab)
        self.assertTrue(self.host.browse_input.hasFocus())
        self.host.browse_input.click()
        APP.processEvents()
        self.assertTrue(self.quick.property("choosingFolder"))
        dialog = next(child for child in self.quick.findChildren(QObject)
                      if child.property("title") == "Select input folder")
        QMetaObject.invokeMethod(dialog, "reject")
        APP.processEvents()
        self.assertFalse(self.quick.property("choosingFolder"))
        dock.setFloating(True)
        self.assertTrue(dock.isFloating())
        dock.close()
        menu = self.quick.findChild(QObject, "inputFolderMenu")
        self.assertFalse(menu.property("checked"))
        QMetaObject.invokeMethod(menu, "triggered")
        self.assertTrue(dock.isVisible())
        self.assertTrue(menu.property("checked"))
        dock.setFloating(False)
        self.host.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        dock.close()
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "resetLayoutMenu"), "triggered")
        APP.processEvents()
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.TopDockWidgetArea)
        self.assertTrue(dock.isVisible())
        self.assertFalse(dock.isFloating())
        dock.setFloating(True)
        self.host.close()
        self.assertFalse(dock.isVisible())

    def test_native_menus_folder_and_about(self):
        menus = self.host.menuBar().actions()
        self.assertEqual([action.text() for action in menus], ["&File", "&View", "&Help"])
        self.assertTrue(self.host.menuBar().isVisible())
        self.assertTrue(self.quick.property("nativeMenus"))
        select = menus[0].menu().actions()[0]
        select.trigger()
        APP.processEvents()
        self.assertTrue(self.quick.property("choosingFolder"))
        dialog = next(child for child in self.quick.findChildren(QObject)
                      if child.property("title") == "Select input folder")
        QMetaObject.invokeMethod(dialog, "reject")
        self.controller.updates._busy = True
        self.controller.updates.changed.emit()
        self.assertFalse(select.isEnabled())
        self.assertFalse(menus[2].menu().actions()[1].isEnabled())
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        seen = []

        def inspect_about():
            about = self.host.findChild(QDialog, "aboutDialog")
            credits = about.findChild(QLabel, "aboutCredits")
            self.assertEqual(credits.text(), "Credits")
            seen.append(credits.toolTip())
            about.reject()

        for _ in range(2):
            QTimer.singleShot(0, inspect_about)
            menus[2].menu().actions()[0].trigger()
            APP.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            self.assertIsNone(self.host.findChild(QDialog, "aboutDialog"))
        self.assertIn("YAMNet 1", seen[0])
        self.assertIn("TensorFlow 2.21.0", seen[0])
        self.assertIn("https://", seen[0])

    def test_preview_dock_moves_floats_reopens_and_resets(self):
        dock = self.host.preview_dock
        preview = self.host.preview.rootObject()
        tree = preview.findChild(QObject, "targetTree")
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertIsNone(self.quick.findChild(QObject, "targetTreePanel"))
        self.assertIs(tree.property("model"), self.controller.targetTree)
        QMetaObject.invokeMethod(preview.findChild(QObject, "openTargetTree"), "clicked")
        QTest.qWait(50)
        dock.setFloating(True)
        QTest.qWait(50)
        self.assertTrue(dock.isFloating())
        self.assertEqual(tree.property("rows"), 76)
        dock.close()
        menu = self.quick.findChild(QObject, "previewMenu")
        self.assertFalse(menu.property("checked"))
        self.assertTrue(self.host.input_dock.isVisible())
        QMetaObject.invokeMethod(menu, "triggered")
        self.assertTrue(dock.isVisible())
        self.assertTrue(menu.property("checked"))
        self.assertEqual(tree.property("rows"), 76)
        dock.setFloating(False)
        self.host.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)
        self.host.tabifyDockWidget(self.host.audio_dock, dock)
        dock.close()
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "resetLayoutMenu"), "triggered")
        APP.processEvents()
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.LeftDockWidgetArea)
        self.assertEqual(self.host.tabifiedDockWidgets(dock), [])
        self.assertTrue(dock.isVisible())
        self.assertFalse(dock.isFloating())
        self.controller.updates._busy = True
        self.controller.updates.changed.emit()
        self.assertFalse(preview.isEnabled())
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        self.assertTrue(preview.isEnabled())
        dock.setFloating(True)
        self.host.close()
        self.assertFalse(dock.isVisible())

    def test_preview_font_palette_and_keyboard_controls(self):
        preview = self.host.preview.rootObject()
        tree = preview.findChild(QObject, "targetTree")
        font = self.host.font()
        font.setPointSize(18)
        self.host.setFont(font)
        self.quick.setProperty("font", font)
        QTest.qWait(50)
        self.assertEqual(preview.property("font").pointSize(), 18)
        self.assertEqual(QQmlProperty.read(preview, "palette.window"),
                         QQmlProperty.read(self.quick, "palette.window"))
        self.host.activateWindow()
        self.host.preview.setFocus()
        collapse = preview.findChild(QObject, "collapseTargetTree")
        expand = preview.findChild(QObject, "openTargetTree")
        collapse.forceActiveFocus()
        QTest.keyClick(self.host.preview, Qt.Key.Key_Tab)
        self.assertTrue(expand.hasActiveFocus())
        QTest.keyClick(self.host.preview, Qt.Key.Key_Space)
        QTest.qWait(50)
        self.assertEqual(tree.property("rows"), 76)
        QTest.keyClick(self.host.preview, Qt.Key.Key_Backtab)
        self.assertTrue(collapse.hasActiveFocus())
        QTest.keyClick(self.host.preview, Qt.Key.Key_Space)
        QTest.qWait(50)
        self.assertEqual(tree.property("rows"), 3)
        image = self.host.preview.grabFramebuffer()
        scale = image.width() / preview.width()
        for button in (collapse, expand):
            self.assertLessEqual(button.mapToScene(QPointF(button.width(), 0)).x(), preview.width())
            position = button.mapToScene(QPointF(5, button.height() / 2))
            background = image.pixelColor(int(position.x() * scale), int(position.y() * scale))
            text = button.property("contentItem").property("color")
            self.assertGreater(abs(text.lightnessF() - background.lightnessF()), 0.3)

    def test_audio_class_completion_add_remove_and_persistence(self):
        self.assertEqual(len(self.host.audio_labels), 521)
        self.assertEqual(set(self.host.audio_thresholds), {"/m/04rlf", "/m/015lz1", "/m/02fxyj"})
        self.assertFalse(self.host.audio_add.isEnabled())
        field = self.host.audio_input
        field.setFocus()
        QTest.keyClicks(field, "spee")
        self.host.audio_completer.setCompletionPrefix(field.text())
        model = self.host.audio_completer.completionModel()
        labels = [model.index(row, 0).data() for row in range(model.rowCount())]
        self.assertIn("Speech", labels)
        self.assertFalse(self.host.audio_add.isEnabled())
        popup = self.host.audio_completer.popup()
        index = model.index(labels.index("Speech"), 0)
        popup.scrollTo(index)
        QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=popup.visualRect(index).center())
        self.assertEqual(field.text(), "Speech")
        self.host.audio_add.click()
        self.assertIn("/m/09x0r", self.host.audio_thresholds)
        self.host.audio_thresholds["/m/09x0r"].setValue(0.7)
        self.assertEqual(dict(Controller().audioClasses)["/m/09x0r"], 0.7)
        field.setText("speech")
        self.assertFalse(self.host.audio_add.isEnabled())
        self.assertNotIn("Speech", self.host.audio_completion_model.stringList())
        self.host.findChild(QPushButton, "removeAudioClass:/m/04rlf").click()
        self.assertNotIn("/m/04rlf", dict(Controller().audioClasses))
        self.assertIn("Music", self.host.audio_completion_model.stringList())
        for mid in list(self.host.audio_thresholds):
            self.host.findChild(QPushButton, f"removeAudioClass:{mid}").click()
        self.assertEqual(Controller().audioClasses, [])
        self.assertEqual(len(self.host.audio_completion_model.stringList()), 521)
        field.setText("music")
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.assertEqual(Controller().audioClasses, [["/m/04rlf", 0.504]])

    def test_audio_dock_settings_visibility_busy_and_reset(self):
        dock = self.host.audio_dock
        self.assertEqual(dock.objectName(), "audioDock")
        self.assertEqual(self.host.dockWidgetArea(dock), Qt.DockWidgetArea.RightDockWidgetArea)
        self.host.audio_thresholds["/m/04rlf"].setValue(0.75)
        self.host.audio_thresholds["/m/015lz1"].setValue(0.85)
        self.host.audio_thresholds["/m/02fxyj"].setValue(0.95)
        self.edit_setting("musicVideoFolder", "Tunes")
        restored = Controller()
        self.assertEqual(dict(restored.audioClasses)["/m/04rlf"], 0.75)
        self.assertEqual(dict(restored.audioClasses)["/m/015lz1"], 0.85)
        self.assertEqual(dict(restored.audioClasses)["/m/02fxyj"], 0.95)
        self.assertEqual(restored.musicVideoFolder, "Tunes")
        self.assertEqual(self.controller.targetTree.item(1).child(1).text(), "Tunes")
        self.controller.updates._busy = True
        self.controller.updates.changed.emit()
        self.assertFalse(self.host.audio_thresholds["/m/04rlf"].isEnabled())
        self.assertFalse(self.host.audio_thresholds["/m/015lz1"].isEnabled())
        self.assertFalse(self.host.audio_thresholds["/m/02fxyj"].isEnabled())
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        dock.setFloating(True)
        dock.close()
        self.assertFalse(self.quick.property("audioVisible"))
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "audioMenu"), "triggered")
        self.assertTrue(dock.isVisible())
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "resetLayoutMenu"), "triggered")
        APP.processEvents()
        self.assertFalse(dock.isFloating())
        dock.setFloating(True)
        self.host.close()
        self.assertFalse(dock.isVisible())

    def test_files_and_folders_are_settings_not_docks(self):
        self.assertIsNone(self.host.findChild(QDockWidget, "foldersDock"))
        self.assertIsNone(self.host.findChild(QDockWidget, "filesDock"))
        self.assertIsNone(self.quick.findChild(QObject, "foldersMenu"))
        self.assertIsNone(self.quick.findChild(QObject, "filesMenu"))
        dialog = self.file_settings()
        self.assertTrue(dialog.findChild(QObject, "filesSettingsFields").property("visible"))
        self.assertTrue(dialog.findChild(QObject, "foldersSettingsFields").property("visible"))

    def test_target_tree_shows_virtual_folders_and_updates_from_settings(self):
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "openTargetTree"), "clicked")
        QTest.qWait(50)
        model = self.controller.targetTree
        self.assertEqual(model.rowCount(), 3)
        self.assertEqual([model.item(row).text() for row in range(3)], ["photo/", "video/", "Data/"])
        self.assertEqual([model.item(row).rowCount() for row in range(3)], [6, 21, 3])
        self.assertEqual([model.item(2).child(row).text() for row in range(3)], ["file.csv", "file.db", "file.txt"])
        self.assertEqual([model.item(row).child(0).text() for row in (0, 1)], ["Landscape-FULL"] * 2)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 76)
        preview = self.host.preview.rootObject()
        rules = self.quick.findChild(QObject, "rulesPanel")
        self.assertLessEqual(self.host.preview_dock.x() + self.host.preview_dock.width(),
                             self.host.centralWidget().x())
        QMetaObject.invokeMethod(tree, "collapse", Q_ARG(int, 0))
        self.host.activateWindow()
        for name, value in (("imageFolder", "Pictures/"), ("videoFolder", "Clips/"),
                            ("dataFolder", "Records/"), ("landscapeFolder", "Wide media")):
            self.edit_setting(name, value)
        APP.processEvents()
        self.assertIs(self.controller.targetTree, model)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 65)
        self.assertEqual([model.item(row).text() for row in range(3)], ["Pictures/", "Clips/", "Records/"])
        self.assertEqual([model.item(row).child(0).text() for row in (0, 1)], ["Wide media"] * 2)
        QMetaObject.invokeMethod(tree, "expand", Q_ARG(int, 0))
        QTest.qWait(50)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 76)
        restored_controller = Controller()
        restored = restored_controller.targetTree
        self.assertEqual([restored.item(row).text() for row in range(3)], ["Pictures/", "Clips/", "Records/"])
        self.assertFalse(model.item(0).isEditable())
        self.assertFalse(model.item(0).child(0).isEditable())

    def test_r3_edits_reveal_current_examples_and_restore_them_on_enable(self):
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        model = self.controller.targetTree
        index = next(i for i, rule in enumerate(self.controller.rules) if rule["id"] == "data_extensions")

        def assert_examples(folder, examples):
            APP.processEvents()
            QMetaObject.invokeMethod(tree, "forceLayout")
            data = model.item(2)
            self.assertEqual(data.text(), folder)
            self.assertEqual([data.child(i).text() for i in range(data.rowCount())], examples)
            self.assertEqual(tree.property("rows"), model.rowCount() + len(examples))

        self.edit_setting("dataExtensions", "csv;json;parquet;xml;")
        assert_examples("Data/", ["file.csv", "file.json", "file.parquet", "file.xml"])
        self.edit_setting("dataExtensions", "csv;parquet;xml;tsv;")
        self.edit_setting("dataFolder", "Records")
        expected = ["file.csv", "file.parquet", "file.xml", "file.tsv"]
        assert_examples("Records", expected)
        self.controller.setEnabled(index, False)
        self.assertEqual(model.findItems("Records"), [])
        self.controller.setEnabled(index, True)
        assert_examples("Records", expected)

    def test_data_preview_tracks_extension_edits_and_empty_list(self):
        self.controller.imageExtensions = ""
        self.controller.videoExtensions = ""
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "openTargetTree"), "clicked")
        QTest.qWait(50)
        data = self.controller.targetTree.item(2)
        self.edit_setting("dataExtensions", " .TXT;csv;TXT;json;xml; ;")
        QTest.qWait(50)
        self.assertEqual(data.rowCount(), 4)
        self.assertEqual([data.child(row).text() for row in range(4)],
                         ["file.txt", "file.csv", "file.json", "file.xml"])
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 10)
        self.assertGreaterEqual(tree.height(), tree.property("implicitHeight") - 1)
        self.assertFalse(data.child(0).isEditable())
        restored = Controller()
        self.assertEqual(restored.targetTree.item(2).child(3).text(), "file.xml")
        self.controller.dataExtensions = "csv"
        QTest.qWait(50)
        self.assertEqual(data.rowCount(), 1)
        self.assertEqual(data.child(0).text(), "file.csv")
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 7)
        self.controller.dataExtensions = ""
        QTest.qWait(50)
        self.assertEqual(data.rowCount(), 0)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 6)

    def test_media_previews_track_extensions_in_roots_and_landscape_folders(self):
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "openTargetTree"), "clicked")
        QTest.qWait(50)
        model = self.controller.targetTree
        self.host.activateWindow()
        for root_row, name, value, expected in (
            (0, "imageExtensions", " .PNG;jpg;PNG;webp; ;", ["file.png", "file.jpg", "file.webp"]),
            (1, "videoExtensions", " .MOV;mp4;MOV;mkv; ;", ["file.mov", "file.mp4", "file.mkv"]),
        ):
            with self.subTest(setting=name):
                media = model.item(root_row)
                landscape = media.child(0)
                self.edit_setting(name, value)
                QTest.qWait(50)
                self.assertEqual([media.child(row).text() for row in range(1 + root_row, media.rowCount())], expected)
                self.assertIs(media.child(0), landscape)
                self.assertEqual(landscape.text(), "Landscape-FULL")
                self.assertEqual([landscape.child(row).text() for row in range(landscape.rowCount())], expected)
                self.assertTrue(all(not landscape.child(row).isEditable() for row in range(landscape.rowCount())))
                self.assertTrue(all(not media.child(row).isEditable() for row in range(media.rowCount())))
                restored = Controller()
                self.assertEqual(restored.targetTree.item(root_row).child(3 + root_row).text(), expected[2])
                self.assertEqual(restored.targetTree.item(root_row).child(0).child(2).text(), expected[2])
                setattr(self.controller, name, "")
                self.assertEqual(media.rowCount(), 1 + root_row)
                self.assertIs(media.child(0), landscape)
                self.assertEqual(landscape.rowCount(), 0)
                setattr(self.controller, name, value)
        QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "openTargetTree"), "clicked")
        QTest.qWait(50)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 24)
        self.assertEqual([model.item(2).child(row).text() for row in range(3)],
                         ["file.csv", "file.db", "file.txt"])

    def test_preview_follows_enabled_rule_destinations(self):
        self.controller.imageExtensions = "jpg"
        self.controller.videoExtensions = "mp4"
        self.controller.dataExtensions = "txt"
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        cases = (
            (set(), []),
            ({"remove_empty_dirs"}, []),
            ({"flatten_images"}, [("photo/", ["file.jpg"])]),
            ({"flatten_videos"}, [("video/", ["file.mp4"])]),
            ({"flatten_videos", "extension"}, [("video/", ["file.mp4"]), ("jpg/", ["file.jpg"]),
                                               ("mp4/", ["file.mp4"]), ("txt/", ["file.txt"])]),
            ({"rename_images"}, [("photo/", [])]),
            ({"rename_videos"}, [("video/", [])]),
            ({"landscape_images"}, [("photo/", ["Landscape-FULL"])]),
            ({"landscape"}, [("video/", ["Landscape-FULL"])]),
            ({"photo_extensions"}, [("photo/", ["file.jpg"])]),
            ({"video_extensions"}, [("video/", ["file.mp4"])]),
            ({"data_extensions"}, [("Data/", ["file.txt"])]),
            ({"extension"}, [("jpg/", ["file.jpg"]), ("mp4/", ["file.mp4"]), ("txt/", ["file.txt"])]),
            ({"extension", "photo_extensions", "landscape_images", "data_extensions"},
             [("photo/", ["Landscape-FULL", "file.jpg"]), ("Data/", ["file.txt"]), ("mp4/", ["file.mp4"])]),
            ({"photo_extensions", "video_extensions", "data_extensions", "landscape", "landscape_images"},
             [("photo/", ["Landscape-FULL", "file.jpg"]), ("video/", ["Landscape-FULL", "file.mp4"]),
              ("Data/", ["file.txt"])]),
        )
        for enabled, expected in cases:
            with self.subTest(enabled=enabled):
                for index, rule in enumerate(self.controller.rules):
                    self.controller.setEnabled(index, rule["id"] in enabled)
                QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "openTargetTree"), "clicked")
                QTest.qWait(50)
                model = self.controller.targetTree
                actual = [(model.item(row).text(), [model.item(row).child(child).text()
                           for child in range(model.item(row).rowCount())]) for row in range(model.rowCount())]
                self.assertEqual(actual, expected)
                QMetaObject.invokeMethod(tree, "forceLayout")
                self.assertEqual(tree.property("rows"), sum(1 + len(children) for name, children in expected)
                                 + len(enabled.intersection({"landscape", "landscape_images"})))
                for row in range(model.rowCount()):
                    for child in range(model.item(row).rowCount()):
                        item = model.item(row).child(child)
                        if item.text() == "Landscape-FULL":
                            self.assertEqual(item.rowCount(), 1)
                            self.assertEqual(item.child(0).text(), "file.jpg" if model.item(row).text() == "photo/" else "file.mp4")
                        else:
                            self.assertEqual(item.rowCount(), 0)
        restored = Controller()
        self.assertEqual(restored.targetTree.rowCount(), 3)
        self.controller.moveRule(0, 1)
        self.assertEqual(self.controller.targetTree.rowCount(), 3)

    def test_preview_scrolls_independently_and_defaults_collapsed(self):
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        preview = self.host.preview.rootObject()
        rules = self.quick.findChild(QObject, "rulesPanel")
        rules_scroll = self.quick.findChild(QObject, "ruleList")
        open_all = self.host.preview.rootObject().findChild(QObject, "openTargetTree")
        collapse_all = self.host.preview.rootObject().findChild(QObject, "collapseTargetTree")
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        preview_height = preview.height()
        rules_y = rules.mapToScene(QPointF(0, 0)).y()
        self.assertLess(rules_y, self.quick.height())
        self.assertGreater(open_all.mapToScene(QPointF(0, 0)).x(), preview.width() / 2)
        self.assertLessEqual(open_all.mapToScene(QPointF(0, open_all.height())).y(),
                             tree.mapToScene(QPointF(0, 0)).y())
        QMetaObject.invokeMethod(open_all, "clicked")
        QTest.qWait(50)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 76)
        self.assertGreater(tree.property("contentHeight"), tree.height())
        self.assertTrue(self.host.preview.rootObject().findChild(QObject, "targetTreeScrollBar").property("visible"))
        tree.setProperty("contentY", 120)
        QTest.qWait(50)
        self.assertGreater(tree.property("contentY"), 0)
        self.assertEqual(rules_scroll.property("contentY"), 0)
        self.assertEqual(preview.height(), preview_height)
        self.assertEqual(rules.mapToScene(QPointF(0, 0)).y(), rules_y)
        QMetaObject.invokeMethod(collapse_all, "clicked")
        QTest.qWait(50)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        self.controller.setEnabled(0, False)
        self.controller.imageExtensions = "png;jpg"
        QTest.qWait(50)
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        self.assertEqual(preview.height(), preview_height)

    def test_landscape_preview_children_start_collapsed(self):
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        QMetaObject.invokeMethod(tree, "expand", Q_ARG(int, 0))
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 9)
        QMetaObject.invokeMethod(tree, "expand", Q_ARG(int, 1))
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 14)
        QMetaObject.invokeMethod(self.host.preview.rootObject().findChild(QObject, "collapseTargetTree"), "clicked")
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 3)
        QMetaObject.invokeMethod(tree, "expand", Q_ARG(int, 0))
        QMetaObject.invokeMethod(tree, "forceLayout")
        self.assertEqual(tree.property("rows"), 9)

    def test_folder_edits_persist_and_sync(self):
        values = {"landscapeFolder": "Wide media", "musicVideoFolder": "Tunes", "videoFolder": "Clips/", "imageFolder": "Pictures/", "dataFolder": "Records/"}
        for name, value in values.items():
            self.edit_setting(name, value)
            self.assertEqual(getattr(self.controller, name), value)
            self.assertEqual(getattr(Controller(), name), value)
        field = self.setting_field("videoFolder")
        self.controller.videoFolder = "Updated/"
        self.assertEqual(field.property("text"), "Updated/")
        landscape = self.setting_field("landscapeFolder")
        landscape.setProperty("text", "bad/name")
        self.assertFalse(landscape.property("acceptableInput"))

    def test_file_settings_search_titles_and_tooltips(self):
        image_aliases = self.setting_field("imageFolderAliases")
        video_aliases = self.setting_field("videoFolderAliases")
        landscape_folder = self.setting_field("landscapeFolder")
        video_folder = self.setting_field("videoFolder")
        video_extensions = self.setting_field("videoExtensions")
        dialog = self.file_settings()
        search = dialog.findChild(QObject, "settingsSearch")
        search.setProperty("text", "semicolons")
        self.assertTrue(dialog.findChild(QObject, "fileSettingsGroup").property("visible"))
        self.assertTrue(dialog.findChild(QObject, "filesSettingsFields").property("visible"))
        self.assertTrue(dialog.findChild(QObject, "foldersSettingsFields").property("visible"))
        self.assertTrue(image_aliases.property("visible"))
        self.assertTrue(video_aliases.property("visible"))
        search.setProperty("text", "Landscape folder")
        self.assertFalse(dialog.findChild(QObject, "filesSettingsFields").property("visible"))
        self.assertTrue(dialog.findChild(QObject, "foldersSettingsFields").property("visible"))
        self.assertTrue(landscape_folder.property("visible"))
        self.assertFalse(video_folder.property("visible"))
        search.setProperty("text", "destination name already exists")
        self.assertTrue(dialog.findChild(QObject, "enumerateConflicts").property("visible"))
        self.assertFalse(video_extensions.property("visible"))

    def test_extension_edits_persist_and_keep_keyboard_order(self):
        for name, value in (("videoExtensions", "mxf;MP4"), ("imageExtensions", "gif;png"), ("dataExtensions", " .CSV;db;txt;")):
            self.edit_setting(name, value)
            self.assertEqual(getattr(self.controller, name), value)
            self.assertEqual(getattr(Controller(), name), value)
        first = self.setting_field("videoExtensions")
        second = self.setting_field("imageExtensions")
        dialog = self.file_settings()
        dialog.requestActivate()
        first.forceActiveFocus()
        QTest.keyClick(dialog, Qt.Key.Key_Tab)
        self.assertTrue(second.property("activeFocus"))
        self.controller.imageExtensions = "webp;jpg"
        self.assertEqual(second.property("text"), "webp;jpg")

    def test_busy_locks_and_close_apply_to_native_host(self):
        fields = [self.host.input_folder, self.host.browse_input, self.file_settings().findChild(QObject, "fileSettingsPage")]
        self.controller.updates._busy = True
        self.controller.updates.changed.emit()
        self.assertTrue(all(not field.isEnabled() for field in fields))
        self.assertFalse(self.host.close())
        self.assertTrue(self.host.isVisible())
        self.controller.updates._busy = False
        self.controller.updates.changed.emit()
        self.assertTrue(all(field.isEnabled() for field in fields))
        process = QProcess()
        process.stateChanged.connect(self.controller.runningChanged)
        with patch.object(self.controller, "process", process):
            process.start(sys.executable, ["-c", "import time; time.sleep(30)"])
            self.assertTrue(process.waitForStarted())
            self.assertFalse(self.host.close())
            self.assertTrue(all(not field.isEnabled() for field in fields))
            process.kill()
            self.assertTrue(process.waitForFinished())
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "settingsMenu"), "triggered")
        APP.processEvents()
        dialog = self.quick.findChild(QObject, "settingsDialog")
        self.assertTrue(dialog.isVisible())
        self.host.audio_dock.setFloating(True)
        self.host.performance_dock.setFloating(True)
        self.assertTrue(self.host.close())
        self.assertFalse(dialog.isVisible())
        self.assertFalse(self.host.audio_dock.isVisible())
        self.assertFalse(self.host.performance_dock.isVisible())

    def test_reset_layout_redocks_and_reopens_both_docks(self):
        self.controller.enumerateConflicts = True
        geometry = self.host.geometry()
        self.host.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.host.audio_dock)
        self.host.performance_dock.setFloating(True)
        self.host.performance_dock.resize(450, 400)
        self.host.audio_dock.close()
        self.host.performance_dock.close()
        menu = self.quick.findChild(QObject, "resetLayoutMenu")
        QMetaObject.invokeMethod(menu, "triggered")
        APP.processEvents()
        for dock, name in ((self.host.audio_dock, "audioMenu"), (self.host.performance_dock, "performanceMenu")):
            expected = Qt.DockWidgetArea.RightDockWidgetArea if dock is self.host.audio_dock else Qt.DockWidgetArea.LeftDockWidgetArea
            self.assertEqual(self.host.dockWidgetArea(dock), expected)
            self.assertFalse(dock.isFloating())
            self.assertTrue(dock.isVisible())
            self.assertTrue(self.quick.findChild(QObject, name).property("checked"))
        self.assertEqual(self.host.geometry(), geometry)
        self.assertTrue(self.controller.enumerateConflicts)
        self.host.tabifyDockWidget(self.host.audio_dock, self.host.performance_dock)
        QMetaObject.invokeMethod(menu, "triggered")
        APP.processEvents()
        self.assertEqual(self.host.tabifiedDockWidgets(self.host.audio_dock), [])

    def test_file_quit_closes_native_host(self):
        QMetaObject.invokeMethod(self.quick.findChild(QObject, "quitMenu"), "triggered")
        APP.processEvents()
        self.assertFalse(self.host.isVisible())

    def test_conflict_checkbox_persists_and_controls_worker(self):
        checkbox = self.file_settings().findChild(QObject, "enumerateConflicts")
        self.assertFalse(checkbox.property("checked"))
        checkbox.setProperty("checked", not checkbox.property("checked"))
        QMetaObject.invokeMethod(checkbox, "toggled")
        self.assertTrue(self.controller.enumerateConflicts)
        self.assertTrue(Controller().enumerateConflicts)
        with patch.object(self.controller, "_launch") as launch:
            self.controller.start()
            self.assertIn("--enumerate-conflicts", launch.call_args.args[1])
            checkbox.setProperty("checked", not checkbox.property("checked"))
            QMetaObject.invokeMethod(checkbox, "toggled")
            self.controller.start(0)
            self.assertNotIn("--enumerate-conflicts", launch.call_args.args[1])
        self.assertFalse(Controller().enumerateConflicts)
        self.controller.enumerateConflicts = True
        self.assertTrue(checkbox.property("checked"))

    def test_install_update_closes_host_and_floating_dock(self):
        with patch.object(self.controller.updates, "check"):
            self.host.menuBar().actions()[2].menu().actions()[1].trigger()
        dialog = self.quick.findChild(QObject, "softwareUpdate")
        self.controller.updates._installer_path = "C:/cache/installer.exe"
        self.host.audio_dock.setFloating(True)
        QMetaObject.invokeMethod(dialog, "installRequested")
        APP.processEvents()
        self.assertFalse(self.host.isVisible())
        self.assertFalse(self.host.audio_dock.isVisible())
        self.assertEqual(self.quick.property("pending_installer"), "C:/cache/installer.exe")

    def test_large_font_and_small_window_keep_fields_accessible(self):
        font = self.host.font()
        font.setPointSize(18)
        self.host.setFont(font)
        self.quick.setProperty("font", font)
        self.host.resize(900, 600)
        APP.processEvents()
        for field in [self.host.input_folder]:
            self.assertGreaterEqual(field.height(), field.sizeHint().height())
            self.assertGreaterEqual(field.width(), field.minimumSizeHint().width())
        scroll = self.host.audio_dock.widget()
        self.assertTrue(scroll.widgetResizable())
        self.assertGreaterEqual(self.quick.width(), 640)
        tree = self.host.preview.rootObject().findChild(QObject, "targetTree")
        preview = self.host.preview.rootObject()
        rules = self.quick.findChild(QObject, "rulesPanel")
        self.assertGreaterEqual(tree.height(), tree.property("implicitHeight") - 1)
        self.assertLessEqual(self.host.preview_dock.x() + self.host.preview_dock.width(),
                             self.host.centralWidget().x())
        pending = [self.quick.contentItem()]
        controls = {}
        while pending:
            item = pending.pop()
            controls[item.objectName()] = item
            pending.extend(item.childItems())
        for name in ("executeRules", "checkAll", "pauseProcessing", "stopProcessing", "cancelProcessing",
                     "openFolderAndQuitOnCompletion", "openOutputFolder", "copyOutput", "clearOutput", "goToBottom"):
            button = controls[name]
            position = button.mapToScene(QPointF(0, 0))
            self.assertGreaterEqual(position.x(), 0, name)
            self.assertLessEqual(position.x() + button.width(), self.quick.width(), name)
            self.assertLessEqual(position.y() + button.height(), self.quick.height(), name)

    def test_rule_columns_remain_readable_in_narrow_window(self):
        self.host.resize(900, 600)
        APP.processEvents()
        scroll = self.quick.findChild(QObject, "settingsScroll")
        self.assertGreaterEqual(scroll.property("contentWidth"), scroll.width())
        expected_media = {"landscape": "video", "extension": "other", "rename_images": "image",
                          "rename_videos": "video", "photo_extensions": "image", "video_extensions": "video",
                          "remove_empty_dirs": "other", "landscape_images": "image", "data_extensions": "other"}
        pending = [self.quick.contentItem()]
        controls = {}
        while pending:
            item = pending.pop()
            controls[item.objectName()] = item
            pending.extend(item.childItems())
        for rule_id, media in expected_media.items():
            name = controls[rule_id + "Enabled"]
            self.assertGreaterEqual(name.width(), name.implicitWidth())
            media_label = controls[rule_id + "MediaType"]
            self.assertEqual(media_label.property("text"), media)
            self.assertLess(controls[rule_id + "RuleType"].x(), media_label.x())
            self.assertLess(media_label.x(), name.x())
        for rule_id in ("photo_extensions", "video_extensions", "data_extensions"):
            self.assertEqual(controls[rule_id + "RuleType"].property("text"), "file")

    def test_layout_restores_in_fresh_process_after_close(self):
        script = r"""
import json, sys
from pathlib import Path
from PySide6.QtCore import QEvent, QObject, QTimer, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from folderconformer import app
qt = QApplication([])
def cleanup():
    host.destroy()
    host.deleteLater()
    qt.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    engine.deleteLater()
    qt.sendPostedEvents(None, QEvent.Type.DeferredDelete)
qt.aboutToQuit.connect(cleanup)
app.user_config_path = lambda *a, **k: Path(sys.argv[1])
controller = app.Controller()
engine = QQmlApplicationEngine()
engine.addImageProvider("standard", app.StandardIconProvider())
engine.setInitialProperties({"controller": controller, "visible": False})
engine.load(QUrl.fromLocalFile(str(Path(app.__file__).parent / "qml/Main.qml")))
quick = engine.rootObjects()[0]
host = app.MainWindow(controller, quick)
host.show()
result = {}
def inspect():
    if sys.argv[2] == "save":
        host.resize(1200, 800)
        host.move(100, 100)
        if sys.argv[3] == "docked":
            host.addDockWidget(Qt.LeftDockWidgetArea, host.audio_dock)
            host.splitDockWidget(host.audio_dock, host.performance_dock, Qt.Vertical)
            host.resizeDocks([host.audio_dock], [340], Qt.Horizontal)
            host.resizeDocks([host.audio_dock, host.performance_dock], [450, 300], Qt.Vertical)
        else:
            for index, dock in enumerate((host.input_dock, host.preview_dock, host.audio_dock, host.performance_dock)):
                dock.setFloating(True)
                dock.setGeometry(160 + (index % 3) * 400, 180 + (index // 3) * 80, 350, 420)
            if sys.argv[3] == "preview_closed":
                host.preview_dock.close()
            if sys.argv[3] == "input_closed":
                host.input_dock.close()
            if sys.argv[3] == "audio_closed":
                host.audio_dock.close()
            if sys.argv[3] == "performance_closed":
                host.performance_dock.close()
    QTest.qWait(100)
    result["window"] = host.geometry().getRect()
    result["docks"] = [
        [dock.objectName(), host.dockWidgetArea(dock).value, dock.isFloating(),
         dock.isVisible(), dock.geometry().getRect(),
         quick.findChild(QObject, menu).property("checked")]
        for dock, menu in ((host.input_dock, "inputFolderMenu"), (host.preview_dock, "previewMenu"), (host.audio_dock, "audioMenu"), (host.performance_dock, "performanceMenu"))
    ]
    host.close()
QTimer.singleShot(100, inspect)
qt.exec()
print(json.dumps(result))
"""
        for scenario in ("docked", "floating", "input_closed", "preview_closed", "audio_closed", "performance_closed"):
            with self.subTest(scenario=scenario):
                with tempfile.TemporaryDirectory() as directory:
                    saved = subprocess.run(
                        [sys.executable, "-c", script, directory, "save", scenario],
                        capture_output=True, text=True, timeout=15)
                    self.assertEqual(saved.returncode, 0, saved.stderr)
                    for _ in range(2):
                        restored = subprocess.run(
                            [sys.executable, "-c", script, directory, "restore", scenario],
                            capture_output=True, text=True, timeout=15)
                        self.assertEqual(restored.returncode, 0, restored.stderr)
                        self.assertEqual(json.loads(restored.stdout), json.loads(saved.stdout))
