# Gesture Media Player

Control a video player, or your whole desktop, with hand gestures in front of a webcam.

![The player, showing the last gesture it recognised](docs/app.png)

## Quick start (Windows)

1. Install [Python 3.12 or newer](https://www.python.org/downloads/) (tick "Add python.exe to PATH") and the 64-bit [VLC player](https://www.videolan.org/vlc/).
2. Download this repository and double-click **`setup.bat`**.
3. Click **Open files**, pick a video and show your hand to the webcam. Next time, use **`run.bat`**.

Other options are in [SETUP.md](SETUP.md). Every gesture is explained in [USER_GUIDE.md](USER_GUIDE.md).

## Two gesture engines

| | CNN | MediaPipe |
|---|---|---|
| Sees | A black and white silhouette of your hand | 21 hand landmarks |
| Classifier | Small PyTorch CNN, trained from scratch | Support vector machine |
| Does | Play and pause the video | Mouse, drawing, air keyboard and voice assistant |

The CNN plays and pauses with an **L-Shape** or a **Thumb**. MediaPipe starts Idle, and separate gestures switch it into each mode. Take your hand out of view for two seconds and it returns to Idle.

```mermaid
flowchart LR
    W[Webcam] --> S{Engine}
    S --> C[CNN] --> V[Play / pause]
    S --> L[Hand landmarks] --> M[SVM] --> D[Mouse / Drawing / Keyboard / Voice]
```

The voice assistant and air keyboard use local models through [Ollama](https://ollama.com), so nothing you say or write is sent to a cloud service. They are optional.

## How accurate is it?

- **CNN: 90.6%** on two people it never saw in training (LeapGestRecog dataset). Those are clean infrared images, so expect less from a webcam with a busy background.
- **SVM: 99.5%** on this project's own landmark data. The test frames come from the same recordings as the training frames, so a new person will see a lower score.

## Training

1. Download [LeapGestRecog](https://www.kaggle.com/datasets/gti-upm/leapgestrecog) and place it so that `data/leapGestRecog/00` to `09` exist.
2. Run `python app/cnn/training/model_train.py`.

To retrain the MediaPipe gestures on your own hand, follow section 5 of `app/mediapipe/GESTURE_GUIDE.txt`.

Run the tests with `python -m pytest`. The design is described in [PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md).

## Credits

Built by [RisavsPath](https://github.com/RisavsPath) and [Sandeep Roy](https://github.com/sandeepr0y) as a capstone project.
