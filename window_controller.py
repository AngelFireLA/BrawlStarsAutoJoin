import atexit
import math
import struct
import threading
import time
from math import pi
import scrcpy
from adbutils import adb, AdbError

brawl_stars_width, brawl_stars_height = 1920, 1080

BRAWL_STARS_PACKAGE = "com.supercell.brawlstars"
META_CTRL_ON = 0x1000
KEYCODES = {
    # Android/system keys
    "back": 4,
    "home": 3,
    "menu": 82,
    "enter": 66,
    "space": 62,
    "tab": 61,
    "escape": 111,
    "esc": 111,

    # Keyboard delete/backspace
    "backspace": 67,
    "del": 67,
    "delete": 67,

    # Modifiers
    "ctrl": 113,
    "ctrl_left": 113,
    "ctrl_right": 114,
    "shift": 59,
    "shift_left": 59,
    "shift_right": 60,
    "alt": 57,
    "alt_left": 57,
    "alt_right": 58,
    "clear": 28,
    "paste": 279,
    "move_end": 123,
    "end": 123,

    # Arrows
    "up": 19,
    "down": 20,
    "left": 21,
    "right": 22,
}

class WindowController:
    def __init__(self, given_port, max_ips="auto"):
        self.width = None
        self.height = None
        self.width_ratio = None
        self.height_ratio = None
        self._rgb_frame_buffer = None
        print("Connecting to ADB...")
        try:
            device_list = adb.device_list()
            if not device_list:
                for port in [given_port, 5555, 16384, 5635] + list(range(5565, 5756, 10)):
                    try:
                        adb.connect(f"127.0.0.1:{port}")
                    except Exception:
                        pass
                device_list = adb.device_list()

            if not device_list:
                raise ConnectionError("No ADB devices found.")

            self.device = device_list[0]
            print(f"Connected to device: {self.device.serial}")

            self.frame_lock = threading.Lock()
            self.max_ips = max_ips
            self.scrcpy_client = scrcpy.Client(device=self.device, max_width=0, bitrate=4000000) if self.max_ips == "auto" else scrcpy.Client(device=self.device, max_width=0, bitrate=4000000, max_fps=self.max_ips)
            self.last_frame = None
            self.last_frame_time = 0.0
            self.FRAME_STALE_TIMEOUT = 15.0

            def on_frame(frame):
                if frame is not None:
                    with self.frame_lock:
                        self.last_frame = frame
                        self.last_frame_time = time.time()

            self.scrcpy_client.add_listener(scrcpy.EVENT_FRAME, on_frame)
            self.scrcpy_client.start(threaded=True)
            atexit.register(self.close)
            print("Scrcpy client started successfully.")

        except Exception as e:
            raise ConnectionError(f"Failed to initialize Scrcpy: {e}")
        self.check_if_brawl_stars_crashed_timer = 5
        self.time_since_checked_if_brawl_stars_crashed = time.time()

    def get_latest_frame(self):
        with self.frame_lock:
            if self.last_frame is None:
                return None, 0.0
            return self.last_frame, self.last_frame_time

    def reconnect_scrcpy(self, max_retries=3):
        for attempt in range(1, max_retries + 1):
            print(f"Scrcpy reconnect attempt {attempt}/{max_retries}")
            try:
                self.scrcpy_client.stop()
            except Exception:
                pass
            time.sleep(1)

            with self.frame_lock:
                self.last_frame = None
                self.last_frame_time = 0.0

            def on_frame(frame):
                if frame is not None:
                    with self.frame_lock:
                        self.last_frame = frame
                        self.last_frame_time = time.time()

            try:
                self.scrcpy_client = scrcpy.Client(device=self.device, max_width=0, bitrate=4000000) if self.max_ips == "auto" else scrcpy.Client(device=self.device, max_width=0, bitrate=4000000, max_fps=self.max_ips)
                self.scrcpy_client.add_listener(scrcpy.EVENT_FRAME, on_frame)
                self.scrcpy_client.start(threaded=True)
            except Exception as e:
                print(f"Scrcpy client creation failed: {e}")
                time.sleep(2 * attempt)
                continue

            deadline = time.time() + 8
            while time.time() < deadline:
                _, ft = self.get_latest_frame()
                if ft > 0 and (time.time() - ft) < 2:
                    print(f"Scrcpy feed restored on attempt {attempt}")
                    return True
                time.sleep(0.5)

            print(f"Attempt {attempt} did not restore frame feed")
            time.sleep(2 * attempt)

        print("All scrcpy reconnect attempts exhausted")
        return False

    def restart_brawl_stars(self):
        self.device.app_stop(BRAWL_STARS_PACKAGE)
        time.sleep(1)
        self.device.app_start(BRAWL_STARS_PACKAGE)
        time.sleep(3)
        self.time_since_checked_if_brawl_stars_crashed = time.time()
        print("Brawl stars restarted successfully.")

    def is_brawl_stars_running(self):
        try:
            opened_app = self.device.app_current().package.strip()
            return opened_app == BRAWL_STARS_PACKAGE.strip()
        except Exception as e:
            print(f"Error checking if Brawl Stars is running: {e}")
            return False

    def screenshot(self):
        c_time = time.time()
        if c_time - self.time_since_checked_if_brawl_stars_crashed > self.check_if_brawl_stars_crashed_timer:
            try:
                opened_app = self.device.app_current().package.strip()
                if not self.is_brawl_stars_running():
                    print(f"Brawl stars has crashed, {opened_app} is the app opened ! Restarting...")
                    self.device.app_start(BRAWL_STARS_PACKAGE)
                    time.sleep(3)
                    self.time_since_checked_if_brawl_stars_crashed = time.time()
                else:
                    self.time_since_checked_if_brawl_stars_crashed = c_time
            except AdbError:
                print("There was an error checking if Brawl Stars is running. Attempting to reconnect scrcpy...")
                if not self.reconnect_scrcpy():
                    print("Reconnect failed -- restarting Brawl Stars")
                    self.restart_brawl_stars()
        frame, frame_time = self.get_latest_frame()

        deadline = time.time() + 15
        while frame is None:
            if time.time() > deadline:
                raise ConnectionError(
                    "No frame received from scrcpy within 15s. "
                    "Check USB/emulator connection."
                )
            print("Waiting for first frame...")
            time.sleep(0.1)
            frame, frame_time = self.get_latest_frame()

        age = time.time() - frame_time
        if frame_time > 0 and age > self.FRAME_STALE_TIMEOUT:
            print(f"WARNING: scrcpy frame is {age:.1f}s stale -- feed may be frozen")

        if not self.width or not self.height:
            self.width = frame.shape[1]
            self.height = frame.shape[0]
            if (self.width, self.height) != (brawl_stars_width, brawl_stars_height):
                print(f"WARNING: Unexpected resolution: {self.width}x{self.height}. Expected {brawl_stars_width}x{brawl_stars_height}. Please set your emulator resolution to 1920x1080 for best results.")
            self.width_ratio = self.width / brawl_stars_width
            self.height_ratio = self.height / brawl_stars_height
        return frame

    def touch_down(self, x, y, pointer_id=0):
        self.scrcpy_client.control.touch(int(x), int(y), scrcpy.ACTION_DOWN, pointer_id)

    def touch_move(self, x, y, pointer_id=0):
        self.scrcpy_client.control.touch(int(x), int(y), scrcpy.ACTION_MOVE, pointer_id)

    def touch_up(self, x, y, pointer_id=0):
        self.scrcpy_client.control.touch(int(x), int(y), scrcpy.ACTION_UP, pointer_id)

    def click(self, x: int, y: int, delay=0.02, already_include_ratio=True, touch_up=True, touch_down=True):
        if not already_include_ratio:
            x = x * self.width_ratio
            y = y * self.height_ratio
        if touch_down: self.touch_down(x, y)
        time.sleep(delay)
        if touch_up: self.touch_up(x, y)

    def press(self, action, delay=0.03):
        if action == "proceed":
            self.click(self.width * 0.5, self.height * 0.78, delay=delay)
            return
        self.key_press(action, delay=delay)

    def swipe(self, start_x, start_y, end_x, end_y, duration=0.2):
        dist_x = end_x - start_x
        dist_y = end_y - start_y
        distance = math.sqrt(dist_x ** 2 + dist_y ** 2)

        if distance == 0:
            return

        step_len = 25
        steps = max(int(distance / step_len), 1)
        step_delay = duration / steps

        self.touch_down(int(start_x), int(start_y), pointer_id=self.PID_ATTACK)
        for i in range(1, steps + 1):
            t = i / steps
            cx = start_x + dist_x * t
            cy = start_y + dist_y * t
            time.sleep(step_delay)
            self.touch_move(int(cx), int(cy), pointer_id=self.PID_ATTACK)
        self.touch_up(int(end_x), int(end_y), pointer_id=self.PID_ATTACK)

    def close(self):
        if hasattr(self, 'scrcpy_client'):
            self.scrcpy_client.stop()

    def _get_keycode(self, key):
        """
        Accepts:
        - string aliases like "ctrl", "back", "enter", "a"
        - raw Android keycode int
        """
        if isinstance(key, int):
            return key

        key = str(key).lower().strip()

        if key in KEYCODES:
            return KEYCODES[key]

        # Letters A-Z
        if len(key) == 1 and "a" <= key <= "z":
            return 29 + (ord(key) - ord("a"))

        # Numbers 0-9
        if len(key) == 1 and "0" <= key <= "9":
            return 7 + int(key)

        raise ValueError(f"Unknown key: {key}")

    def key_down(self, key):
        self._send_keycode(key, scrcpy.ACTION_DOWN)

    def key_up(self, key):
        self._send_keycode(key, scrcpy.ACTION_UP)

    def _send_keycode(self, key, action, repeat=0, meta_state=0):
        keycode = self._get_keycode(key)
        if not meta_state:
            self.scrcpy_client.control.keycode(keycode, action, repeat=repeat)
            return

        packet = struct.pack(">B", scrcpy.TYPE_INJECT_KEYCODE)
        packet += struct.pack(">Biii", action, keycode, repeat, meta_state)
        if self.scrcpy_client.control_socket is not None:
            with self.scrcpy_client.control_socket_lock:
                self.scrcpy_client.control_socket.send(packet)

    def key_press_meta(self, key, meta_state, delay=0.03):
        self._send_keycode(key, scrcpy.ACTION_DOWN, meta_state=meta_state)
        time.sleep(delay)
        self._send_keycode(key, scrcpy.ACTION_UP, meta_state=meta_state)

    def key_press(self, key, delay=0.03, repeat=0):
        if repeat <= 0:
            self.key_down(key)
            time.sleep(delay)
            self.key_up(key)
            return

        for _ in range(repeat):
            self.key_down(key)
            time.sleep(delay)
            self.key_up(key)
            time.sleep(delay)

    def input_text(self, text: str):
        self.scrcpy_client.control.text(str(text))

    def paste_text(self, text: str, paste=True):
        self.scrcpy_client.control.set_clipboard(str(text), paste=paste)

    def clear_focused_text(self):
        self.key_press_meta("a", META_CTRL_ON)
        time.sleep(0.05)
        self.key_press("backspace")
        time.sleep(0.05)
        self.key_press("move_end")
        time.sleep(0.05)
        self.key_press("clear")
        self.key_press("backspace", repeat=32, delay=0.01)

    def keys_down(self, keys, maintain=True, delay=0.03):
        """
        Example:
            self.keys_down(["ctrl", "back"], maintain=True)
            self.keys_down(["a", "b", "c"], maintain=False)

        maintain=True:
            ctrl down
            wait
            back down
            wait
            back up
            ctrl up

        maintain=False:
            key down/up
            wait
            next key down/up
            wait
        """
        if isinstance(keys, str):
            keys = [keys]

        pressed_keys = []

        if maintain:
            for key in keys:
                self.key_down(key)
                pressed_keys.append(key)
                time.sleep(delay)
            for key in reversed(pressed_keys):
                self.key_up(key)
                time.sleep(delay)
        else:
            for key in keys:
                self.key_press(key, delay=delay)
                time.sleep(delay)
