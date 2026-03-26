# AirCanvas ✋🎨

Draw on your screen using nothing but your hand and a webcam.
Pinch your **thumb + index finger** together to draw; release to lift the "pen".

---

## How it works

```
Webcam frame
    │
    ▼
MediaPipe Hands ──► 21 hand landmarks (x, y, z) per frame
    │
    ▼
Pinch detection
  distance(thumb_tip, index_tip) / frame_diagonal < threshold?
    │
    ├─ YES → cursor midpoint mapped to canvas → circle + line stamped on BGRA canvas
    └─ NO  → pen lifted, stroke ends
    │
    ▼
Alpha-blend canvas over live webcam feed → cv2.imshow
```

### Why this is the same as a resistive touchscreen

A resistive touchscreen works by measuring voltage divider ratios across two
flexible sheets (X-axis layer and Y-axis layer). When you press them together,
the ADC reads a voltage, the firmware converts it to (X, Y) coordinates, and
the OS draws a cursor.

AirCanvas does the same thing in software:

| Touchscreen concept       | AirCanvas equivalent                       |
| ------------------------- | ------------------------------------------ |
| Resistive sheet contact   | thumb–index pinch (distance < threshold)   |
| ADC voltage → coordinate  | landmark `.x`, `.y` (0–1) → pixel multiply |
| Sampling rate (poll loop) | `cv2.waitKey(1)` frame loop (~30–60 fps)   |
| Coordinate mapping        | `int(lm.x * W), int(lm.y * H)`             |
| Pen-up / pen-down         | `pinching = dist < PINCH_THRESHOLD`        |
| Smoothing filter          | Exponential Moving Average on midpoint     |

---

## Install & Run

**1. Clone or download the project files:**

```
air_canvas.py
requirements.txt
README.md
```

**2. (Recommended) Create a virtual environment:**

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

**3. Install dependencies:**

```bash
pip install -r requirements.txt
```

**4. Run:**

```bash
python air_canvas.py
```

Make sure your webcam is plugged in (device 0 is used by default).

---

## Controls

| Key                     | Action              |
| ----------------------- | ------------------- |
| **Pinch** thumb + index | Draw                |
| **Release** fingers     | Lift pen            |
| `1`                     | Red                 |
| `2`                     | Green               |
| `3`                     | Blue                |
| `4`                     | Yellow              |
| `5`                     | White               |
| `E`                     | Toggle eraser       |
| `C`                     | Clear canvas        |
| `S`                     | Save drawing as PNG |
| `Q` / `Esc`             | Quit                |

---

## Tuning

Open `air_canvas.py` and adjust the constants at the top:

| Constant          | Default | Effect                                          |
| ----------------- | ------- | ----------------------------------------------- |
| `PINCH_THRESHOLD` | `0.045` | Lower → need tighter pinch to activate          |
| `BRUSH_RADIUS`    | `8`     | Stroke thickness in pixels                      |
| `ERASER_RADIUS`   | `30`    | Eraser width                                    |
| `SMOOTHING`       | `0.55`  | EMA alpha — higher = snappier, lower = smoother |

---
