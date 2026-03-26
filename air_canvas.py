"""
AirCanvas — Draw in the air with your fingers.

Controls
--------
  Pinch thumb + index  → draw
  1  Red
  2  Green
  3  Blue
  4  Yellow
  5  White
  E  Toggle eraser (thick white brush)
  C  Clear canvas
  S  Save screenshot  (aircanvas_<timestamp>.png)
  Q / Esc  Quit
"""

import cv2
import mediapipe as mp
import numpy as np
import time

# ── tunable constants ────────────────────────────────────────────────────────
PINCH_THRESHOLD   = 0.045   # fraction of frame diagonal; tighten to ~0.03 for precision
BRUSH_RADIUS      = 8       # drawing circle radius (px)
ERASER_RADIUS     = 30
SMOOTHING         = 0.55    # EMA alpha: higher = less smoothing, more responsive
MIN_HAND_CONF     = 0.7
MIN_TRACK_CONF    = 0.6
PALETTE = {
    "1": ("Red",    (  0,   0, 220)),
    "2": ("Green",  (  0, 200,   0)),
    "3": ("Blue",   (220,   0,   0)),
    "4": ("Yellow", (  0, 220, 220)),
    "5": ("White",  (255, 255, 255)),
}
UI_FONT   = cv2.FONT_HERSHEY_SIMPLEX
UI_SCALE  = 0.55
UI_THICK  = 1

# ── helpers ──────────────────────────────────────────────────────────────────

def landmark_px(lm, w, h):
    return int(lm.x * w), int(lm.y * h)

def pinch_dist(a, b, diag):
    """Normalised Euclidean distance between two (x,y) pixel points."""
    return np.hypot(a[0]-b[0], a[1]-b[1]) / diag

def ema(prev, curr, alpha):
    if prev is None:
        return curr
    return (int(alpha*curr[0] + (1-alpha)*prev[0]),
            int(alpha*curr[1] + (1-alpha)*prev[1]))

def draw_hud(frame, color_name, color_bgr, pinching, eraser, canvas_alpha=0.0):
    h, w = frame.shape[:2]
    # color swatch + name
    swatch = [(10, 10), (40, 40)]
    cv2.rectangle(frame, swatch[0], swatch[1], color_bgr, -1)
    cv2.rectangle(frame, swatch[0], swatch[1], (200,200,200), 1)
    cv2.putText(frame, color_name, (50, 32), UI_FONT, UI_SCALE, (220,220,220), UI_THICK)

    # state badge
    if eraser:
        badge, bcol = "ERASER", (80, 80, 80)
    elif pinching:
        badge, bcol = "DRAWING", color_bgr
    else:
        badge, bcol = "HOVER",  (100, 100, 100)
    cv2.putText(frame, badge, (w-120, 32), UI_FONT, UI_SCALE, bcol, UI_THICK+1)

    # key hints at bottom
    hints = "[1-5] Color  [E] Eraser  [C] Clear  [S] Save  [Q] Quit"
    cv2.putText(frame, hints, (10, h-10), UI_FONT, 0.44, (160,160,160), 1)

def blend_canvas(frame, canvas):
    """Alpha-blend the transparent drawing canvas onto the webcam frame."""
    mask = canvas[:, :, 3:4] / 255.0          # (H,W,1) float
    frame[:] = (frame * (1 - mask) + canvas[:, :, :3] * mask).astype(np.uint8)

# ── main ─────────────────────────────────────────────────────────────────────

def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam.")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT,  720)

    ret, frame = cap.read()
    H, W = frame.shape[:2]
    diag = np.hypot(W, H)

    # BGRA canvas (A=0 → transparent)
    canvas = np.zeros((H, W, 4), dtype=np.uint8)

    mp_hands = mp.solutions.hands
    hands    = mp_hands.Hands(
        max_num_hands=1,
        min_detection_confidence=MIN_HAND_CONF,
        min_tracking_confidence=MIN_TRACK_CONF,
    )

    color_key   = "1"
    color_name  = PALETTE[color_key][0]
    color_bgr   = PALETTE[color_key][1]
    eraser      = False
    prev_pt     = None
    smoothed_pt = None
    was_pinching = False

    print("AirCanvas running — press Q or Esc to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)          # mirror so it feels natural

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = hands.process(rgb)

        pinching = False

        if result.multi_hand_landmarks:
            lms = result.multi_hand_landmarks[0].landmark

            thumb_tip = landmark_px(lms[4],  W, H)
            index_tip = landmark_px(lms[8],  W, H)
            mid_pt    = ((thumb_tip[0]+index_tip[0])//2,
                         (thumb_tip[1]+index_tip[1])//2)

            # smooth the cursor
            smoothed_pt = ema(smoothed_pt, mid_pt, SMOOTHING)

            # pinch detection
            dist     = pinch_dist(thumb_tip, index_tip, diag)
            pinching = dist < PINCH_THRESHOLD

            # draw fingertip indicators
            cv2.circle(frame, thumb_tip, 6, (180, 180, 180), -1)
            cv2.circle(frame, index_tip, 6, (180, 180, 180), -1)
            cv2.line(frame, thumb_tip, index_tip, (200, 200, 200), 1)

            if pinching:
                r      = ERASER_RADIUS if eraser else BRUSH_RADIUS
                draw_c = (255, 255, 255) if eraser else color_bgr

                if was_pinching and prev_pt is not None:
                    # thick line between frames for smooth strokes
                    cv2.line(canvas, prev_pt, smoothed_pt,
                             (*draw_c, 255) if not eraser else (0,0,0,0),
                             r * 2)
                cv2.circle(canvas, smoothed_pt,
                           r,
                           (*draw_c, 255) if not eraser else (0,0,0,0),
                           -1)
                prev_pt = smoothed_pt
            else:
                prev_pt = None

            was_pinching = pinching

        else:
            smoothed_pt  = None
            prev_pt      = None
            was_pinching = False

        # draw cursor ring at smoothed position
        if smoothed_pt:
            ring_col = (255,255,255) if eraser else color_bgr
            r_ring   = ERASER_RADIUS if eraser else BRUSH_RADIUS
            cv2.circle(frame, smoothed_pt, r_ring+2, ring_col, 1)

        blend_canvas(frame, canvas)
        draw_hud(frame, color_name if not eraser else "Eraser",
                 (80,80,80) if eraser else color_bgr, pinching, eraser)

        cv2.imshow("AirCanvas", frame)

        key = cv2.waitKey(1) & 0xFF
        ch  = chr(key) if key < 128 else ""

        if key in (ord('q'), ord('Q'), 27):
            break
        elif ch in PALETTE:
            color_key  = ch
            color_name = PALETTE[ch][0]
            color_bgr  = PALETTE[ch][1]
            eraser     = False
        elif ch in ('e', 'E'):
            eraser = not eraser
        elif ch in ('c', 'C'):
            canvas[:] = 0
        elif ch in ('s', 'S'):
            ts   = time.strftime("%Y%m%d_%H%M%S")
            name = f"aircanvas_{ts}.png"
            # save a composite (frame not included — pure canvas on white)
            bg   = np.full((H, W, 3), 255, dtype=np.uint8)
            blend_canvas(bg, canvas)
            cv2.imwrite(name, bg)
            print(f"Saved → {name}")

    cap.release()
    cv2.destroyAllWindows()
    hands.close()


if __name__ == "__main__":
    main()
