import time
from threading import Event

import torch
import cv2
import torchvision.transforms.v2.functional as F

from PyQt5.QtCore import QThread, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QImage

from app.cnn.nn import SimpleCNNv2

CATEGORIES = (
    "Palm", "L-Shape", "Fist", "Fist Moved", "Thumb",
    "Index Finger", "OK Sign", "Palm Moved", "C-Shape", "Down",
)
MEDIAPIPE_CATEGORIES = CATEGORIES + (
    "Activate Mouse", "Activate Drawing", "Activate Keyboard", "Activate Voice",
    "Exit Mode", "Left Click", "Right Click", "Double Click", "Drag Hold",
)


class GestureWorker(QThread):
    trigger_play_pause = pyqtSignal()
    frame_ready = pyqtSignal(QImage)
    status_changed = pyqtSignal(str)
    gesture_changed = pyqtSignal(int, str)
    interaction_mode_changed = pyqtSignal(str)

    def __init__(self, model_path):
        super().__init__()
        self.model_path = model_path
        self._stop_event = Event()
        self._mode = 0
        self._ai_hci = None
        self._detector = None
        self._last_seen = 0.0
        self._last_mp_gesture = None
        self._interaction_mode = None

    @pyqtSlot(int)
    def set_mode(self, mode):
        self._mode = mode

    def _load_cnn(self):
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = SimpleCNNv2(in_channels=1, num_classes=len(CATEGORIES))
        model.load_state_dict(torch.load(self.model_path, map_location=device, weights_only=True))
        return model.to(device).eval(), device

    def _load_mediapipe(self, frame):
        from app.mediapipe.config.config import CONFIDENCE_TOPK, HAND_LOST_TIMEOUT
        from app.mediapipe.core.classifier import GestureClassifier
        from app.mediapipe.core.detector import HandDetector
        from app.mediapipe.core.feature_engineering import FeatureEngineer
        from app.mediapipe.runtime import build_app

        features = FeatureEngineer()
        classifier = GestureClassifier()
        detector = HandDetector()
        try:
            height, width = frame.shape[:2]
            self._ai_hci = build_app(width, height)
        except Exception:
            detector.close()
            raise
        self._detector = detector
        self._features = features
        self._classifier = classifier
        self._topk = CONFIDENCE_TOPK
        self._hand_lost_timeout = HAND_LOST_TIMEOUT
        self._last_seen = time.time()

    def _show_mediapipe_gesture(self, gesture_id):
        if gesture_id != self._last_mp_gesture:
            self._last_mp_gesture = gesture_id
            label = (MEDIAPIPE_CATEGORIES[gesture_id] if 0 <= gesture_id < len(MEDIAPIPE_CATEGORIES)
                     else f"Gesture {gesture_id}")
            self.gesture_changed.emit(1, label)

    def _process_mediapipe(self, frame):
        from app.mediapipe.runtime import process_frame

        frame, self._last_seen = process_frame(
            self._ai_hci, self._detector, self._features, self._classifier,
            frame, self._last_seen, self._topk, self._hand_lost_timeout,
            on_gesture=self._show_mediapipe_gesture,
        )
        mode = self._ai_hci["mode_manager"].get_mode()
        if mode != self._interaction_mode:
            self._interaction_mode = mode
            self.interaction_mode_changed.emit("Idle" if mode == "NORMAL" else mode.title())
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb.shape
        # The queued signal can outlive the NumPy buffer.
        self.frame_ready.emit(QImage(rgb.data, width, height, width * channels, QImage.Format_RGB888).copy())

    @staticmethod
    def _predict_cnn(model, device, frame):
        height, width = frame.shape[:2]
        size = min(300, height, width)
        x, y = (width - size) // 2, (height - size) // 2
        gray = cv2.cvtColor(frame[y:y + size, x:x + size], cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        image = torch.from_numpy(binary)[None, None].to(device=device, dtype=torch.float32)
        image = F.resize(image, [64, 64]) / 255.0
        with torch.no_grad():
            confidence, index = model(image).softmax(dim=1).max(dim=1)
        return CATEGORIES[index.item()], confidence.item()

    def run(self):
        camera = None
        self.status_changed.emit("Opening webcam…")
        try:
            camera = cv2.VideoCapture(0)
            if not camera.isOpened():
                self.status_changed.emit("Could not open the webcam. Video playback is still available.")
                return
            camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            self._read_frames(camera)
        except Exception as exc:
            self.status_changed.emit(f"Gesture recognition stopped. {exc}")
        finally:
            if camera is not None:
                camera.release()
            if self._ai_hci is not None:
                try:
                    self._ai_hci["mode_manager"].force_idle()
                finally:
                    self._detector.close()

    def _read_frames(self, camera):
        active_mode = None
        model = None
        previous_gesture = None
        last_action = 0.0
        missed_frame = False

        while not self._stop_event.is_set():
            ok, frame = camera.read()
            if self._stop_event.is_set():
                break
            if not ok or frame is None:
                if not missed_frame:
                    self.status_changed.emit("Webcam stopped sending frames. Retrying…")
                    missed_frame = True
                if self._ai_hci is not None and time.time() - self._last_seen > self._hand_lost_timeout:
                    self._ai_hci["mode_manager"].force_idle()
                self._stop_event.wait(0.1)
                continue

            mode = self._mode
            if mode != active_mode:
                if active_mode == 1 and self._ai_hci is not None:
                    self._ai_hci["mode_manager"].force_idle()
                active_mode = mode
                ready = True
                status = "Webcam ready"
                try:
                    if mode == 0 and model is None:
                        self.status_changed.emit("Loading CNN model…")
                        model, device = self._load_cnn()
                    elif mode == 1 and self._ai_hci is None:
                        self.status_changed.emit("Starting MediaPipe…")
                        self._load_mediapipe(frame)
                except Exception as exc:
                    ready = False
                    engine = "CNN model" if mode == 0 else "MediaPipe engine"
                    status = f"Could not load the {engine}. {exc}"
                self.status_changed.emit(status)
            elif missed_frame:
                self.status_changed.emit(status)

            missed_frame = False
            if not ready:
                self._stop_event.wait(0.1)
                continue
            if self._stop_event.is_set() or mode != self._mode:
                continue

            frame = cv2.flip(frame, 1)
            if mode == 1:
                self._process_mediapipe(frame)
                continue

            gesture, confidence = self._predict_cnn(model, device, frame)
            if confidence > 0.8 and gesture != previous_gesture:
                self.gesture_changed.emit(0, gesture)
                now = time.monotonic()
                if gesture in ("L-Shape", "Thumb") and now - last_action > 1.0:
                    self.trigger_play_pause.emit()
                    last_action = now
                previous_gesture = gesture

    def stop(self):
        self._stop_event.set()
        return self.wait(2000)
