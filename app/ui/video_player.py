import sys
from pathlib import Path

import vlc
from PyQt5.QtCore import QSignalBlocker, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence, QPixmap
from PyQt5.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QShortcut, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)


class VideoPlayer(QMainWindow):
    gesture_mode_changed = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Media Player")
        self.resize(1000, 630)
        self.setStyleSheet("""
            QWidget { background: #171b23; color: #f1f4fa; }
            QPushButton, QComboBox {
                background: #293343; border: 1px solid #4e6075;
                border-radius: 5px; padding: 6px 10px;
            }
            QPushButton:hover, QComboBox:hover { background: #384964; }
            QPushButton:focus, QComboBox:focus { border-color: #8cbaff; }
            QPushButton:disabled { color: #a7b4c6; background: #212833; }
            QPushButton#play { background: #224f89; }
            QPushButton#play:hover { background: #30639f; }
            QPushButton#play:disabled { background: #212833; }
            QSlider::groove:horizontal { background: #4e6075; height: 4px; }
            QSlider::handle:horizontal {
                background: #90beff; width: 12px; margin: -4px 0; border-radius: 6px;
            }
            QSlider::handle:horizontal:disabled { background: #647187; }
        """)

        self.playlist = []
        self.current_index = -1
        self._last_gestures = ["—", "—"]
        self._interaction_mode = "Idle"
        self.instance = vlc.Instance()
        if self.instance is None:
            raise RuntimeError("VLC could not create a playback instance.")
        self.mediaplayer = self.instance.media_player_new()
        if self.mediaplayer is None:
            raise RuntimeError("VLC could not create a media player.")

        self._build_ui()
        self.mediaplayer.video_set_key_input(False)
        self._refresh_playback()
        self.timer = QTimer(self, interval=250)
        self.timer.timeout.connect(self._refresh_playback)
        self.timer.start()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        surfaces = QHBoxLayout()
        self.video_frame = QWidget()
        self.video_frame.setStyleSheet("background: #080a0f;")
        self.video_frame.setMinimumSize(280, 160)
        surfaces.addWidget(self.video_frame, 3)
        self.ai_hci_preview = QLabel(alignment=Qt.AlignCenter)
        self.ai_hci_preview.setStyleSheet("background: #080a0f;")
        self.ai_hci_preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.ai_hci_preview.setMinimumWidth(160)
        self.ai_hci_preview.hide()
        surfaces.addWidget(self.ai_hci_preview, 2)
        layout.addLayout(surfaces, 1)

        timeline = QHBoxLayout()
        self.seek = QSlider(Qt.Horizontal)
        self.seek.setAccessibleName("Playback position")
        self.seek.setToolTip("Seek through the video")
        self.seek.setTracking(False)
        self.seek.valueChanged.connect(self.mediaplayer.set_time)
        self.seek.sliderMoved.connect(self._show_time)
        self.time_label = QLabel("0:00 / 0:00")
        timeline.addWidget(self.seek, 1)
        timeline.addWidget(self.time_label)
        layout.addLayout(timeline)

        controls = QHBoxLayout()
        self.btn_open = self._button(controls, "Open files", "Open one or more videos", self.open_files)
        self.btn_prev = self._button(controls, "Previous", "Play the previous file", self.prev_video)
        self.btn_play = self._button(controls, "Play", "Play or pause (Space)", self.play_pause_video)
        self.btn_play.setObjectName("play")
        self.btn_next = self._button(controls, "Next", "Play the next file", self.next_video)
        shortcut = QShortcut(QKeySequence(Qt.Key_Space), self)
        shortcut.setAutoRepeat(False)
        shortcut.activated.connect(self.play_pause_video)
        controls.addStretch()

        volume = QSlider(Qt.Horizontal)
        volume.setAccessibleName("Volume")
        volume.setToolTip("Adjust playback volume")
        volume.setRange(0, 100)
        volume.setValue(100)
        volume.setMaximumWidth(130)
        volume.valueChanged.connect(self.mediaplayer.audio_set_volume)
        self.volume = volume
        controls.addWidget(QLabel("Volume"))
        controls.addWidget(volume)
        layout.addLayout(controls)

        gestures = QHBoxLayout()
        gestures.addWidget(QLabel("Gesture engine"))
        self.combo_gesture_method = QComboBox()
        self.combo_gesture_method.addItems(["CNN", "MediaPipe"])
        self.combo_gesture_method.setToolTip("Choose the webcam gesture engine")
        self.combo_gesture_method.currentIndexChanged.connect(self._change_gesture_mode)
        gestures.addWidget(self.combo_gesture_method)
        self.mode_label = QLabel()
        self.gesture_label = QLabel()
        gestures.addWidget(self.mode_label)
        gestures.addWidget(self.gesture_label)
        gestures.addStretch()
        layout.addLayout(gestures)
        self.gesture_status = QLabel("Opening webcam…", wordWrap=True)
        self.gesture_status.setStyleSheet("color: #c5d2e4;")
        layout.addWidget(self.gesture_status)
        self._refresh_gesture_labels()

        handle = int(self.video_frame.winId())
        if sys.platform == "win32":
            self.mediaplayer.set_hwnd(handle)
        elif sys.platform.startswith("linux"):
            self.mediaplayer.set_xwindow(handle)
        elif sys.platform == "darwin":
            self.mediaplayer.set_nsobject(handle)

    @staticmethod
    def _button(layout, text, tooltip, callback):
        button = QPushButton(text)
        button.setToolTip(tooltip)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    @staticmethod
    def _format_time(milliseconds):
        hours, seconds = divmod(max(0, milliseconds) // 1000, 3600)
        minutes, seconds = divmod(seconds, 60)
        return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"

    def _show_time(self, position):
        elapsed = self._format_time(position)
        duration = self._format_time(self.seek.maximum())
        self.time_label.setText(f"{elapsed} / {duration}")

    def _refresh_playback(self):
        self.btn_play.setEnabled(bool(self.playlist))
        self.btn_play.setText("Pause" if self.mediaplayer.is_playing() else "Play")
        self.btn_prev.setEnabled(self.current_index > 0)
        self.btn_next.setEnabled(0 <= self.current_index < len(self.playlist) - 1)
        length = max(0, self.mediaplayer.get_length())
        self.seek.setEnabled(length > 0 and bool(self.mediaplayer.is_seekable()))
        if not self.seek.isSliderDown():
            with QSignalBlocker(self.seek):
                self.seek.setRange(0, length)
                self.seek.setValue(max(0, self.mediaplayer.get_time()))
            self._show_time(self.seek.value())

    def open_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Open Video Files", "", "Video Files (*.mp4 *.avi *.mkv *.mov);;All Files (*)",
        )
        if files:
            self.playlist = files
            self.current_index = 0
            self.play_current_video()

    def play_current_video(self):
        path = self.playlist[self.current_index]
        self.video_frame.setToolTip(Path(path).name)
        self.mediaplayer.set_media(self.instance.media_new(path))
        self.mediaplayer.play()
        self.mediaplayer.audio_set_volume(self.volume.value())
        self._refresh_playback()

    def play_pause_video(self):
        if not self.playlist:
            return
        if self.mediaplayer.is_playing():
            self.mediaplayer.pause()
        else:
            self.mediaplayer.play()
        self._refresh_playback()

    def next_video(self):
        if 0 <= self.current_index < len(self.playlist) - 1:
            self.current_index += 1
            self.play_current_video()

    def prev_video(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.play_current_video()

    def _change_gesture_mode(self, mode):
        self.ai_hci_preview.clear()
        self.ai_hci_preview.setVisible(mode == 1)
        self._interaction_mode = "Idle"
        self._refresh_gesture_labels()
        self.gesture_mode_changed.emit(mode)

    def _refresh_gesture_labels(self):
        mode = self.combo_gesture_method.currentIndex()
        mode_name = "CNN" if mode == 0 else f"MediaPipe · {self._interaction_mode}"
        self.mode_label.setText(f"Mode: {mode_name}")
        self.gesture_label.setText(f"Last gesture: {self._last_gestures[mode]}")

    def show_gesture_status(self, status):
        self.gesture_status.setText(status)

    def show_gesture(self, mode, gesture):
        self._last_gestures[mode] = gesture
        self._refresh_gesture_labels()

    def show_interaction_mode(self, mode):
        self._interaction_mode = mode
        self._refresh_gesture_labels()

    def update_ai_hci_preview(self, image):
        if self.combo_gesture_method.currentIndex() == 1:
            pixmap = QPixmap.fromImage(image)
            self.ai_hci_preview.setPixmap(
                pixmap.scaled(self.ai_hci_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def closeEvent(self, event):
        self.timer.stop()
        self.mediaplayer.stop()
        super().closeEvent(event)
