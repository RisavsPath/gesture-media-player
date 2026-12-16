# Setup

## Windows, automatic

1. Install [Python 3.12 or newer](https://www.python.org/downloads/). Tick **"Add python.exe to PATH"** in the installer.
2. Install the 64-bit [VLC player](https://www.videolan.org/vlc/).
3. Get the code with **Code > Download ZIP** on GitHub and extract it, or run:
   ```
   git clone https://github.com/RisavsPath/gesture-media-player.git
   ```
4. Double-click **`setup.bat`**. It installs the packages (PyTorch is large, so this can take a while) and opens the app.

After that, use **`run.bat`**.

## By hand

```
python -m pip install -r requirements.txt
python main.py
```

The project is developed and tested on Windows.

## Optional: voice assistant and air keyboard

Install [Ollama](https://ollama.com/download), then download the two models once:

```
ollama pull gemma2:2b
ollama pull moondream
```

The speech recognition model downloads by itself the first time you use Voice mode. On Windows the assistant can open websites, Notepad, Calculator, Paint and File Explorer, and nothing else.

## Optional settings

Copy `.env.example` to `.env` if VLC is in an unusual folder (`VLC_PATH`) or you want to load your own CNN (`MODEL_PATH`).

## If something goes wrong

| Problem | Fix |
|---|---|
| "VLC unavailable" | Install the 64-bit VLC, or set `VLC_PATH` to its folder |
| "Could not open the webcam" | Close other apps using the camera, and allow desktop apps in Windows Settings > Privacy & security > Camera |
| A gesture is not recognised | Use even light and a plain background, and keep one hand fully in view |
| Choosing MediaPipe shows "Starting MediaPipe…" for a while | The first start is slow. Give it up to half a minute |
