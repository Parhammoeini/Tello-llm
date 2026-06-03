# drone.py
from djitellopy import Tello
import logging
import time
import threading
import cv2

log = logging.getLogger(__name__)

class DroneController:
    def __init__(self):
        self.tello = Tello()
        self.is_flying = False
        self.keep_recording = True
        self.executing = False
        self._current_frame = None

    def connect(self):
        self.tello.connect(wait_for_state=False)
        self.tello.streamon()
        log.info("Warming up camera...")
        time.sleep(2.0)

        # 1. Start Keepalive thread
        self.keepalive_thread = threading.Thread(target=self._keepalive)
        self.keepalive_thread.daemon = True
        self.keepalive_thread.start()

        # 2. Start Background Live Video Stream thread
        self.stream_thread = threading.Thread(target=self._video_stream_loop)
        self.stream_thread.daemon = True
        self.stream_thread.start()

        log.info("Connected and live stream initialized!")

    def _keepalive(self):
        while self.keep_recording:
            time.sleep(5)
            if self.is_flying and not self.executing:
                try:
                    self.tello.send_command_without_return("command")
                except:
                    pass

    def _video_stream_loop(self):
        """Background thread running at 30FPS to display the live stream window."""
        log.info("Starting live stream UI window...")
        frame_read = self.tello.get_frame_read()
        
        while self.keep_recording:
            try:
                frame = frame_read.frame
                if frame is not None:
                    self._current_frame = frame
                    # Tello frames are RGB; OpenCV imshow expects BGR
                    bgr_frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                    
                    # Draw a center target overlay on the display stream
                    h, w, _ = bgr_frame.shape
                    cv2.circle(bgr_frame, (w // 2, h // 2), 7, (0, 255, 0), -1)
                    
                    cv2.imshow("DJI Tello - Live Video Feed", bgr_frame)
                    
                # OpenCV windows require waitKey to process underlying UI events
                if cv2.waitKey(30) & 0xFF == 27: # ESC key within stream breaks window
                    break
            except Exception as e:
                time.sleep(0.1)
        
        cv2.destroyAllWindows()

    def get_telemetry(self) -> dict:
        def safe(fn):
            try: return fn()
            except: return -1
        return {
            "battery": safe(self.tello.get_battery),
            "height":  safe(self.tello.get_height),
            "temp":    safe(self.tello.get_temperature),
            "yaw":     safe(self.tello.get_yaw),
        }

    def get_frame(self):
        """Safely pulls the latest synchronized frame captured by the thread loop."""
        return self._current_frame

    def takeoff(self):
        time.sleep(3.0)
        self.tello.takeoff()
        self.is_flying = True
        self.executing = False

    def land(self):
        self.keep_recording = False
        self.executing = True
        try:
            self.tello.land()
        except Exception as e:
            log.warning(f"Land failed (may have auto-landed): {e}")
        self.is_flying = False
        self.executing = False

    def move(self, direction: str, cm: int):
        self.executing = True
        cm = max(20, min(500, int(cm)))
        direction = direction.replace("backward", "back").replace("forwards", "forward")
        try:
            getattr(self.tello, f"move_{direction}")(cm)
        except Exception as e:
            self.executing = False
            raise e
        self.executing = False

    def rotate(self, direction: str, degrees: int):
        degrees = max(1, min(360, int(degrees)))
        if direction == "cw":
            self.tello.rotate_clockwise(degrees)
        else:
            self.tello.rotate_counter_clockwise(degrees)

    def hover(self, seconds: float):
        time.sleep(seconds)