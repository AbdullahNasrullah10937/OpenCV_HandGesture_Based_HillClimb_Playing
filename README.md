# Hill Climb Gesture Controller

An OpenCV and MediaPipe-powered computer vision application that translates real-time hand gestures via webcam into keyboard inputs (`Left` and `Right` arrow keys). It is designed to control arcade driving games like **Hill Climb Racing** hands-free.

---

## 🎮 How it Works

The application tracks your hands via webcam, estimates the number of extended fingers, and uses a state-tracking algorithm to trigger key presses:

* **mirrored view** is active, meaning you match the hands on-screen as you would in a mirror.
* **Right Hand (Open Palm)** $\rightarrow$ **GAS** (Holds the `Right` arrow key).
* **Left Hand (Closed Fist)** $\rightarrow$ **BRAKE** (Holds the `Left` arrow key).

---

## ✨ Features

- **Real-Time Hand Landmarks**: Tracks 21 coordinates per hand at a high FPS rate using Google MediaPipe Hand Landmarker.
- **Robust Debounce Logic**: State transitions require a configurable number of consecutive matching frames to prevent flickering or accidental triggers.
- **Dynamic Tuning HUD**: Control model behavior in real-time using built-in OpenCV sliders:
  - **Debounce N**: Frames required to confirm a state change.
  - **Palm Req**: Minimum number of extended fingers to count as an open palm (accelerator).
  - **Fist Req**: Maximum number of extended fingers to count as a fist (brake).
  - **Min Conf %**: Minimum confidence threshold for hand detection (dynamically rebuilds the tracking engine on the fly).
- **Interactive UI Overlay**:
  - Draws detailed skeletons and color-coded joints indicating current states (🟢 Green for gas, 🔴 Red for brake, 🟡 Yellow for neutral).
  - On-screen telemetry pedals visualizing key-press states.
  - Live diagnostics panel showing FPS, active key states, and current settings.
  - Transparent instruction overlay on startup that automatically dismisses when a hand is first detected.
- **Safe Exit & Key Release**: A fail-safe routine catches exits or errors and automatically releases all held keyboard keys, preventing stuck inputs on your host system.

---

## 🛠️ Installation & Setup

### 1. Prerequisites
- Python 3.8 or higher
- A working webcam

### 2. Install Dependencies
Install the required Python packages:
```bash
pip install opencv-python mediapipe pydirectinput
```

### 3. Run the App
Launch the controller by running:
```bash
python main.py
```

> 💡 **Note**: On the first execution, the application will automatically download the required Google MediaPipe model (`hand_landmarker.task`, ~7.8 MB) if it is not already present in the project directory.

---

## 🏁 How to Play

1. Run `python main.py`.
2. Position your camera so your hands are clearly visible in the frame.
3. Bring up your target game (e.g., *Hill Climb Racing*) in a focused browser window or game window next to the webcam window.
4. Show your hands to the camera to dismiss the startup guide.
5. Use your **Right Hand (Open Palm)** to accelerate and your **Left Hand (Closed Fist)** to brake!
6. Press `q` while focused on the webcam window to exit safely.
