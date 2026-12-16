import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from PyQt5.QtWidgets import QApplication, QMessageBox

# Torch must resolve its DLLs before VLC changes the Windows search path.
from app.gesture_worker import GestureWorker

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = ROOT / "models" / "cnn_gesture_model_new.pth"


def main():
    load_dotenv(ROOT / ".env")
    model_path = ROOT / (os.getenv("MODEL_PATH") or DEFAULT_MODEL)
    vlc_path = os.getenv("VLC_PATH")
    if sys.platform == "win32" and not vlc_path:
        vlc_path = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "VideoLAN" / "VLC"

    app = QApplication(sys.argv)
    dll_directory = None
    try:
        if vlc_path:
            vlc_directory = ROOT / vlc_path
            if sys.platform == "win32" and vlc_directory.is_dir():
                dll_directory = os.add_dll_directory(str(vlc_directory))
                os.environ["PYTHON_VLC_LIB_PATH"] = str(vlc_directory / "libvlc.dll")
        from app.ui.video_player import VideoPlayer

        player = VideoPlayer()
    except (ImportError, OSError, RuntimeError) as exc:
        QMessageBox.critical(
            None, "VLC unavailable",
            "Install the VLC desktop application with the same architecture as Python. "
            "If VLC is installed in a custom folder, set VLC_PATH to its install directory.\n\n"
            f"{exc}",
        )
        return 1

    worker = GestureWorker(model_path)
    player.gesture_mode_changed.connect(worker.set_mode)
    worker.trigger_play_pause.connect(player.play_pause_video)
    worker.frame_ready.connect(player.update_ai_hci_preview)
    worker.status_changed.connect(player.show_gesture_status)
    worker.gesture_changed.connect(player.show_gesture)
    worker.interaction_mode_changed.connect(player.show_interaction_mode)
    player.show()
    worker.start()
    try:
        return app.exec_()
    finally:
        if not worker.stop():
            # A camera driver or a loading model can block the thread. Exit after the UI closes.
            os._exit(0)
        if dll_directory is not None:
            dll_directory.close()


if __name__ == "__main__":
    sys.exit(main())
