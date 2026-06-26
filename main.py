import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import pydirectinput
import time
import os
import urllib.request

# Disable PyDirectInput fail-safe to avoid crash if mouse cursor moves to screen corner
pydirectinput.FAILSAFE = False

# Constants for Hand Skeleton Connections
CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),      # Thumb
    (0, 5), (5, 6), (6, 7), (7, 8),      # Index finger
    (9, 10), (10, 11), (11, 12),         # Middle finger
    (13, 14), (14, 15), (15, 16),        # Ring finger
    (17, 18), (18, 19), (19, 20),        # Pinky
    (5, 9), (9, 13), (13, 17), (0, 17)   # Palm boundary
]

KEY_MAPPING = {
    "Left": "right",   # MediaPipe "Left" (Physical Right Hand) -> 'right' arrow key
    "Right": "left"    # MediaPipe "Right" (Physical Left Hand) -> 'left' arrow key
}

class HandStateTracker:
    def __init__(self, label, debounce_frames=3):
        self.label = label
        self.debounce_frames = debounce_frames
        self.raw_state = "ABSENT"
        self.confirmed_state = "ABSENT"
        self.consecutive_count = 0

    def update(self, is_present, raw_gesture=None):
        target_state = raw_gesture if is_present else "ABSENT"
        
        if target_state == self.raw_state:
            self.consecutive_count += 1
        else:
            self.raw_state = target_state
            self.consecutive_count = 1
            
        if self.consecutive_count >= self.debounce_frames:
            self.confirmed_state = target_state

def download_model_if_needed(model_path="hand_landmarker.task"):
    if not os.path.exists(model_path):
        print(f"Downloading {model_path} from Google storage...")
        url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
        try:
            urllib.request.urlretrieve(url, model_path)
            print("Download complete.")
        except Exception as e:
            print(f"Error downloading model: {e}")
            raise e

def draw_pedal(image, x1, y1, x2, y2, label, active, color):
    """Draws a styled pedal/telemetry indicator on the screen."""
    h, w, _ = image.shape
    overlay = image.copy()
    
    # Rounded/rectangular background box
    cv2.rectangle(overlay, (x1, y1), (x2, y2), (40, 40, 40), -1)
    
    if active:
        # Fill pedal with color if active
        cv2.rectangle(overlay, (x1 + 3, y1 + 3), (x2 - 3, y2 - 3), color, -1)
        text_color = (255, 255, 255)
    else:
        # Draw outline if inactive
        cv2.rectangle(overlay, (x1, y1), (x2, y2), (100, 100, 100), 2, cv2.LINE_AA)
        text_color = (150, 150, 150)
        
    image[:] = cv2.addWeighted(overlay, 0.7, image, 0.3, 0)
    
    # Draw text inside pedal
    tx = x1 + (x2 - x1) // 2 - 25
    ty = y1 + (y2 - y1) // 2 + 7
    cv2.putText(image, label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2, cv2.LINE_AA)

def draw_startup_instructions(image):
    """Draws a beautiful semi-transparent instructions card in the center of the frame."""
    h, w, _ = image.shape
    overlay = image.copy()
    
    # Outer box
    cx1, cy1 = w // 2 - 230, h // 2 - 140
    cx2, cy2 = w // 2 + 230, h // 2 + 100
    
    cv2.rectangle(overlay, (cx1, cy1), (cx2, cy2), (20, 20, 20), -1)
    cv2.rectangle(overlay, (cx1, cy1), (cx2, cy2), (0, 255, 255), 2, cv2.LINE_AA)
    
    image[:] = cv2.addWeighted(overlay, 0.8, image, 0.2, 0)
    
    # Text headers
    cv2.putText(image, "HILL CLIMB GESTURE CONTROL", (w // 2 - 190, h // 2 - 100), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(image, "-" * 38, (w // 2 - 190, h // 2 - 80), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 100), 1, cv2.LINE_AA)
                
    # Controls layout
    instructions = [
        "Right Hand (Open Palm)  -> ACCELERATE (Hold Right Key)",
        "Left Hand (Closed Fist)  -> BRAKE (Hold Left Key)",
        "",
        "  * Mirror view is active: match hands on-screen.",
        "  * Use sliders at the top to tune responsiveness.",
        "  * Focus browser window to start driving!"
    ]
    
    y = h // 2 - 50
    for inst in instructions:
        if "->" in inst:
            # Highlight instructions
            cv2.putText(image, inst, (w // 2 - 210, y), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)
        else:
            cv2.putText(image, inst, (w // 2 - 210, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1, cv2.LINE_AA)
        y += 22

    cv2.putText(image, "[ SHOW HANDS TO BEGIN ]", (w // 2 - 110, h // 2 + 75), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2, cv2.LINE_AA)

def main():
    model_path = "hand_landmarker.task"
    download_model_if_needed(model_path)

    # Window Configuration
    window_name = "Hill Climb Gesture Controller"
    cv2.namedWindow(window_name)

    # OpenCV Dynamic Tuning Sliders
    cv2.createTrackbar("Debounce N", window_name, 3, 10, lambda x: None)
    cv2.createTrackbar("Palm Req", window_name, 4, 5, lambda x: None)
    cv2.createTrackbar("Fist Req", window_name, 1, 3, lambda x: None)
    cv2.createTrackbar("Min Conf %", window_name, 70, 100, lambda x: None)

    # State Trackers
    trackers = {
        "Left": HandStateTracker("Left", debounce_frames=3),
        "Right": HandStateTracker("Right", debounce_frames=3)
    }

    # Keyboard State Monitors
    is_key_pressed = {
        "right": False,
        "left": False
    }

    # Detector Configuration
    base_options = python.BaseOptions(model_asset_path=model_path)
    active_conf = 0.7
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=2,
        min_hand_detection_confidence=active_conf,
        min_hand_presence_confidence=active_conf,
        min_tracking_confidence=active_conf
    )

    detector = vision.HandLandmarker.create_from_options(options)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        detector.close()
        return

    print("Phase 6 Polish App Active.")
    print("---------------------------------")
    print("Telemetries & UI Polish enabled.")
    print("Show hands to dismiss the Startup Overlay.")
    print("Press 'q' in the camera window to quit.")

    prev_time = time.time()
    has_detected_hand = False

    try:
        while cap.isOpened():
            success, frame = cap.read()
            if not success:
                print("Error: Empty camera frame.")
                break

            # 1. Update sliders
            debounce_n = cv2.getTrackbarPos("Debounce N", window_name)
            debounce_n = max(1, debounce_n)
            
            palm_req = cv2.getTrackbarPos("Palm Req", window_name)
            palm_req = max(1, palm_req)
            
            fist_req = cv2.getTrackbarPos("Fist Req", window_name)
            
            conf_percent = cv2.getTrackbarPos("Min Conf %", window_name)
            conf_val = max(10, conf_percent) / 100.0

            trackers["Left"].debounce_frames = debounce_n
            trackers["Right"].debounce_frames = debounce_n

            if abs(conf_val - active_conf) > 0.01:
                print(f"[Model Tune] Rebuilding model: Confidence = {conf_val:.2f}")
                detector.close()
                options = vision.HandLandmarkerOptions(
                    base_options=base_options,
                    running_mode=vision.RunningMode.IMAGE,
                    num_hands=2,
                    min_hand_detection_confidence=conf_val,
                    min_hand_presence_confidence=conf_val,
                    min_tracking_confidence=conf_val
                )
                detector = vision.HandLandmarker.create_from_options(options)
                active_conf = conf_val

            # Mirror frame
            frame = cv2.flip(frame, 1)
            h, w, c = frame.shape

            # Convert to RGB and detect
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            result = detector.detect(mp_image)

            detected_labels = set()

            if result.hand_landmarks and result.handedness:
                has_detected_hand = True  # Permanently dismiss startup overlay once hand is first seen
                
                for hand_landmarks, handedness_list in zip(result.hand_landmarks, result.handedness):
                    category = handedness_list[0]
                    label = getattr(category, 'category_name', getattr(category, 'display_name', 'Unknown'))
                    
                    if label not in ["Left", "Right"]:
                        continue
                    
                    detected_labels.add(label)

                    # Hand skeleton check (same finger counting algorithm)
                    extended_fingers = 0
                    tips = [8, 12, 16, 20]
                    pips = [6, 10, 14, 18]
                    for tip_idx, pip_idx in zip(tips, pips):
                        if hand_landmarks[tip_idx].y < hand_landmarks[pip_idx].y:
                            extended_fingers += 1
                    
                    if hand_landmarks[4].y < hand_landmarks[2].y:
                        extended_fingers += 1

                    if extended_fingers >= palm_req:
                        raw_state = "OPEN"
                    elif extended_fingers <= fist_req:
                        raw_state = "FIST"
                    else:
                        raw_state = "NEUTRAL"

                    # Update Debounce Tracker
                    trackers[label].update(is_present=True, raw_gesture=raw_state)
                    confirmed_state = trackers[label].confirmed_state

                    # Dynamic overlay color codes
                    if confirmed_state == "OPEN":
                        state_color = (0, 255, 0)      # Green
                    elif confirmed_state == "FIST":
                        state_color = (0, 0, 255)      # Red
                    else:
                        state_color = (0, 255, 255)    # Yellow

                    # Draw skeletons
                    for start_idx, end_idx in CONNECTIONS:
                        start_pt = hand_landmarks[start_idx]
                        end_pt = hand_landmarks[end_idx]
                        x1, y1 = int(start_pt.x * w), int(start_pt.y * h)
                        x2, y2 = int(end_pt.x * w), int(end_pt.y * h)
                        cv2.line(frame, (x1, y1), (x2, y2), (220, 220, 220), 2, cv2.LINE_AA)

                    # Draw joints
                    for idx, lm in enumerate(hand_landmarks):
                        cx, cy = int(lm.x * w), int(lm.y * h)
                        if idx in [4, 8, 12, 16, 20]:
                            cv2.circle(frame, (cx, cy), 7, state_color, -1)
                        else:
                            cv2.circle(frame, (cx, cy), 4, (120, 120, 120), -1)

                    # Draw wrist label
                    wrist = hand_landmarks[0]
                    wx, wy = int(wrist.x * w), int(wrist.y * h)
                    
                    display_text = f"{label}: {confirmed_state}"
                    cv2.putText(frame, display_text, (wx - 60, wy - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 0), 4, cv2.LINE_AA)
                    cv2.putText(frame, display_text, (wx - 60, wy - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.75, state_color, 2, cv2.LINE_AA)

            # Update absent trackers
            for label in ["Left", "Right"]:
                if label not in detected_labels:
                    trackers[label].update(is_present=False)

            # --- Process Key Trigger Actions ---
            # Right Hand (MediaPipe "Left") -> Accel
            accel_tracker = trackers["Left"]
            if accel_tracker.confirmed_state == "OPEN":
                if not is_key_pressed["right"]:
                    pydirectinput.keyDown("right")
                    is_key_pressed["right"] = True
                    print("[Input Action] HELD 'right' arrow (GAS)")
            else:
                if is_key_pressed["right"]:
                    pydirectinput.keyUp("right")
                    is_key_pressed["right"] = False
                    print("[Input Action] RELEASED 'right' arrow (GAS)")

            # Left Hand (MediaPipe "Right") -> Brake
            brake_tracker = trackers["Right"]
            if brake_tracker.confirmed_state == "FIST":
                if not is_key_pressed["left"]:
                    pydirectinput.keyDown("left")
                    is_key_pressed["left"] = True
                    print("[Input Action] HELD 'left' arrow (BRAKE)")
            else:
                if is_key_pressed["left"]:
                    pydirectinput.keyUp("left")
                    is_key_pressed["left"] = False
                    print("[Input Action] RELEASED 'left' arrow (BRAKE)")

            # --- Telemetry Pedals HUD ---
            # Brake Pedal Graphic (Bottom Left)
            draw_pedal(frame, 30, h - 90, 130, h - 30, "BRAKE", is_key_pressed["left"], (0, 0, 255))
            # Accelerator/Gas Pedal Graphic (Bottom Right)
            draw_pedal(frame, w - 130, h - 90, w - 30, h - 30, "GAS", is_key_pressed["right"], (0, 255, 0))

            # --- Dashboard overlay panel ---
            overlay = frame.copy()
            cv2.rectangle(overlay, (5, 45), (425, 155), (10, 10, 10), -1)
            frame = cv2.addWeighted(overlay, 0.6, frame, 0.4, 0)

            settings_str = f"HUD Tuned: Deb={debounce_n} | Palm={palm_req} | Fist={fist_req} | Conf={active_conf:.2f}"
            cv2.putText(frame, settings_str, (15, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)

            # Draw status strings
            y_offset = 95
            for label in ["Left", "Right"]:
                tracker = trackers[label]
                if tracker.confirmed_state == "OPEN":
                    col = (0, 255, 0)
                elif tracker.confirmed_state == "FIST":
                    col = (0, 0, 255)
                elif tracker.confirmed_state == "ABSENT":
                    col = (150, 150, 150)
                else:
                    col = (0, 255, 255)
                    
                target_key = KEY_MAPPING[label]
                is_pressed_str = "ACTIVE" if is_key_pressed[target_key] else "IDLE"
                debug_str = f"{label} -> {tracker.confirmed_state:7} | Key '{target_key:5}': {is_pressed_str} ({tracker.consecutive_count})"
                cv2.putText(frame, debug_str, (15, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
                y_offset += 25

            # Calculate and render FPS
            curr_time = time.time()
            fps = 1.0 / (curr_time - prev_time)
            prev_time = curr_time
            cv2.putText(frame, f"FPS: {int(fps)}", (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)

            # --- Startup instructions card (if no hands detected yet) ---
            if not has_detected_hand:
                draw_startup_instructions(frame)

            # Show window frame
            cv2.imshow(window_name, frame)

            # Break on 'q' key press
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        # Crucial Safety Cleanup
        print("\nReleasing all keyboard bindings...")
        for key, pressed in is_key_pressed.items():
            if pressed:
                pydirectinput.keyUp(key)
                print(f"[Cleanup] Key Up: '{key}'")
        cap.release()
        cv2.destroyAllWindows()
        detector.close()
        print("Done.")

if __name__ == "__main__":
    main()
