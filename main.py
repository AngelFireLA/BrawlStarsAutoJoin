import os
import socket
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv, set_key

from discord_bot import start_bot
from state_finder import get_state, quit_shop, click_star_drop, close_pop_up
from web_ui.app import create_app
from window_controller import WindowController


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
DEFAULT_EMULATOR_PORT = 5037
DEFAULT_STATE_CHECK_COOLDOWN = 1.0
DEFAULT_TEAM_MESSAGE = "hi"
DEFAULT_TEAM_MESSAGE_TIMES = 3
DEFAULT_TEAM_MESSAGE_COOLDOWN = 8.0


@dataclass
class BotSettings:
    account_token: str
    guild_id: int | None
    channel_ids: list[int]
    emulator_port: int = DEFAULT_EMULATOR_PORT
    state_check_cooldown: float = DEFAULT_STATE_CHECK_COOLDOWN
    team_message: str = DEFAULT_TEAM_MESSAGE
    team_message_times: int = DEFAULT_TEAM_MESSAGE_TIMES
    team_message_cooldown: float = DEFAULT_TEAM_MESSAGE_COOLDOWN

    def validate(self):
        if not self.account_token:
            raise ValueError("Discord account token is required.")
        if not self.guild_id:
            raise ValueError("Guild ID is required.")
        if not self.channel_ids:
            raise ValueError("At least one channel ID is required.")
        if self.emulator_port <= 0:
            raise ValueError("Emulator port must be a positive number.")
        if self.state_check_cooldown <= 0:
            raise ValueError("State check cooldown must be greater than zero.")
        if not self.team_message.strip():
            raise ValueError("Team message is required.")
        if self.team_message_times < 1:
            raise ValueError("Message amount must be at least 1.")
        if self.team_message_cooldown < 0:
            raise ValueError("Message cooldown cannot be negative.")

    def public_dict(self):
        return {
            "account_token": self.account_token,
            "guild_id": self.guild_id or "",
            "channel_ids": ",".join(str(channel_id) for channel_id in self.channel_ids),
            "emulator_port": self.emulator_port,
            "state_check_cooldown": self.state_check_cooldown,
            "team_message": self.team_message,
            "team_message_times": self.team_message_times,
            "team_message_cooldown": self.team_message_cooldown,
        }


class TeamCodeQueue:
    def __init__(self):
        self._items = deque()
        self._lock = threading.Lock()

    def clear(self):
        with self._lock:
            self._items.clear()

    def append(self, item):
        with self._lock:
            self._items.append(item)

    def pop_left(self):
        with self._lock:
            if not self._items:
                return None
            return self._items.popleft()

    def snapshot(self):
        with self._lock:
            return list(self._items)

    def __len__(self):
        with self._lock:
            return len(self._items)

    def __bool__(self):
        return len(self) > 0


def _parse_int_list(raw_value: str | None) -> list[int]:
    values = []
    for part in (raw_value or "").split(","):
        part = part.strip()
        if part:
            values.append(int(part))
    return values


def load_settings() -> BotSettings:
    load_dotenv(ENV_PATH)
    guild_id = os.getenv("GUILD_ID")
    return BotSettings(
        account_token=os.getenv("ACCOUNT_TOKEN", "").strip(),
        guild_id=int(guild_id) if guild_id else None,
        channel_ids=_parse_int_list(os.getenv("CHANNELS_IDS")),
        emulator_port=int(os.getenv("EMULATOR_PORT", DEFAULT_EMULATOR_PORT)),
        state_check_cooldown=float(os.getenv("STATE_CHECK_COOLDOWN", DEFAULT_STATE_CHECK_COOLDOWN)),
        team_message=os.getenv("TEAM_MESSAGE", DEFAULT_TEAM_MESSAGE),
        team_message_times=int(os.getenv("TEAM_MESSAGE_TIMES", DEFAULT_TEAM_MESSAGE_TIMES)),
        team_message_cooldown=float(os.getenv("TEAM_MESSAGE_COOLDOWN", DEFAULT_TEAM_MESSAGE_COOLDOWN)),
    )


def save_settings(settings: BotSettings):
    ENV_PATH.touch(exist_ok=True)
    set_key(str(ENV_PATH), "ACCOUNT_TOKEN", settings.account_token)
    set_key(str(ENV_PATH), "GUILD_ID", str(settings.guild_id))
    set_key(str(ENV_PATH), "CHANNELS_IDS", ",".join(str(channel_id) for channel_id in settings.channel_ids))
    set_key(str(ENV_PATH), "EMULATOR_PORT", str(settings.emulator_port))
    set_key(str(ENV_PATH), "STATE_CHECK_COOLDOWN", str(settings.state_check_cooldown))
    set_key(str(ENV_PATH), "TEAM_MESSAGE", settings.team_message)
    set_key(str(ENV_PATH), "TEAM_MESSAGE_TIMES", str(settings.team_message_times))
    set_key(str(ENV_PATH), "TEAM_MESSAGE_COOLDOWN", str(settings.team_message_cooldown))


class BotRuntime:
    def __init__(self, settings: BotSettings):
        self.settings = settings
        self.team_codes = TeamCodeQueue()
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.running = False
        self.discord_started = False
        self.bot_thread = None
        self.worker_thread = None
        self.started_at = None
        self.current_state = "idle"
        self.current_action = "Waiting for start"
        self.last_team_code = None
        self.last_error = None
        self.join_attempts = 0
        self.last_message_sent_at = 0.0

    def configure(self, data):
        with self.lock:
            if self.discord_started:
                raise RuntimeError("Settings are locked after the Discord listener starts. Restart the app to change them.")

            settings = BotSettings(
                account_token=str(data.get("account_token", "")).strip(),
                guild_id=int(data["guild_id"]) if str(data.get("guild_id", "")).strip() else None,
                channel_ids=_parse_int_list(str(data.get("channel_ids", ""))),
                emulator_port=int(data.get("emulator_port") or DEFAULT_EMULATOR_PORT),
                state_check_cooldown=float(data.get("state_check_cooldown") or DEFAULT_STATE_CHECK_COOLDOWN),
                team_message=str(data.get("team_message", DEFAULT_TEAM_MESSAGE)),
                team_message_times=int(data.get("team_message_times") or DEFAULT_TEAM_MESSAGE_TIMES),
                team_message_cooldown=float(data.get("team_message_cooldown") or DEFAULT_TEAM_MESSAGE_COOLDOWN),
            )
            settings.validate()
            save_settings(settings)
            self.settings = settings
            self.last_error = None

    def start(self):
        with self.lock:
            if self.running:
                return
            if self.worker_thread and self.worker_thread.is_alive():
                raise RuntimeError("Automation is still stopping. Try again in a moment.")
            self.settings.validate()
            self.stop_event.clear()
            self.running = True
            self.started_at = time.time()
            self.current_state = "starting"
            self.current_action = "Starting automation"
            self.last_error = None

            if not self.discord_started:
                self.discord_started = True
                self.bot_thread = threading.Thread(target=self._discord_loop, daemon=True)
                self.bot_thread.start()

            self.worker_thread = threading.Thread(target=self._automation_loop, daemon=True)
            self.worker_thread.start()

    def stop(self):
        self.stop_event.set()
        with self.lock:
            self.running = False
            self.current_action = "Automation stopped"

    def status(self):
        with self.lock:
            uptime = int(time.time() - self.started_at) if self.started_at and self.running else 0
            return {
                "running": self.running,
                "discord_started": self.discord_started,
                "state": self.current_state,
                "action": self.current_action,
                "queue": self.team_codes.snapshot(),
                "queue_count": len(self.team_codes),
                "last_team_code": self.last_team_code,
                "last_error": self.last_error,
                "join_attempts": self.join_attempts,
                "uptime": uptime,
            }

    def _set_status(self, *, state=None, action=None, error=None):
        with self.lock:
            if state is not None:
                self.current_state = state
            if action is not None:
                self.current_action = action
            if error is not None:
                self.last_error = str(error)

    def _discord_loop(self):
        try:
            self._set_status(action="Connecting Discord listener")
            start_bot(self.settings.account_token, self.settings.guild_id, self.settings.channel_ids, self.team_codes)
        except Exception as exc:
            with self.lock:
                self.discord_started = False
            self._set_status(action="Discord listener stopped", error=exc)

    def _automation_loop(self):
        window_controller = None
        time_since_last_state_check = 0
        state_actions = {}

        try:
            window_controller = WindowController(self.settings.emulator_port)
            self._set_status(state="unknown", action="Connected to emulator")
            state_actions = {
                "shop": lambda: quit_shop(window_controller),
                "popup": lambda: close_pop_up(window_controller),
                "lobby": lambda: self.join_team(window_controller),
                "in_team": lambda: self.spam_message(window_controller),
                "star_drop_regular": lambda: click_star_drop(window_controller, "regular"),
                "star_drop_angelic": lambda: click_star_drop(window_controller, "angelic"),
                "star_drop_demonic": lambda: click_star_drop(window_controller, "demonic"),
            }

            while not self.stop_event.is_set():
                screenshot = window_controller.screenshot()
                if time.time() - time_since_last_state_check >= self.settings.state_check_cooldown:
                    new_state = get_state(screenshot)
                    if new_state != self.current_state:
                        self._set_status(state=new_state, action=f"State changed to {new_state}")
                    
                    state_actions.get(new_state, lambda: self._set_status(action="Watching screen"))()
                    time_since_last_state_check = time.time()
                time.sleep(0.1)
        except Exception as exc:
            self._set_status(action="Automation crashed", error=exc)
        finally:
            if window_controller:
                window_controller.close()
            with self.lock:
                self.running = False
                if not self.stop_event.is_set() and not self.last_error:
                    self.current_action = "Automation stopped"

    def join_team(self, wc):
        team_code = self.team_codes.pop_left()
        if not team_code:
            self._set_status(action="Lobby ready, waiting for team code")
            return

        self._set_status(action=f"Joining team {team_code}")
        self.last_team_code = team_code
        self.join_attempts += 1

        wc.click(1415 * wc.width_ratio, 575 * wc.height_ratio)
        time.sleep(0.4)
        wc.click(1280 * wc.width_ratio, 1000 * wc.height_ratio)
        time.sleep(0.4)
        wc.click(1280 * wc.width_ratio, 820 * wc.height_ratio)
        time.sleep(0.4)
        wc.click(970 * wc.width_ratio, 380 * wc.height_ratio)
        time.sleep(0.4)

        wc.clear_focused_text()
        time.sleep(0.2)
        wc.keys_down(list(team_code), maintain=False)
        time.sleep(0.2)

        wc.click(970 * wc.width_ratio, 590 * wc.height_ratio)
        self._set_status(action=f"Attempted to join team {team_code}")
        time.sleep(3)

    def spam_message(self, wc):
        message = self.settings.team_message
        times = self.settings.team_message_times
        cooldown = self.settings.team_message_cooldown

        if time.time() - self.last_message_sent_at < cooldown:
            self._set_status(action="In team, waiting before next message")
            return

        self._set_status(action="In team, opening chat")
        wc.click(1235 * wc.width_ratio, 680 * wc.height_ratio)
        time.sleep(0.4)
        wc.click(1380 * wc.width_ratio, 700 * wc.height_ratio)
        for i in range(times):
            time.sleep(0.4)
            wc.click(1340 * wc.width_ratio, 1000 * wc.height_ratio)
            time.sleep(0.3)
            self._set_status(action=f"Typing team message: {message}")
            try:
                wc.input_text(message)
            except Exception:
                wc.keys_down([char for char in message if char.isalnum() or char == " "], maintain=False)
            time.sleep(0.1)
            wc.keys_down(["enter"], maintain=False)
        self.last_message_sent_at = time.time()
        self._set_status(action=f"Sent team message {times}x: {message}")
        wc.click(1820 * wc.width_ratio, 45 * wc.height_ratio)

def find_free_port(preferred_port=5000):
    for port in range(preferred_port, preferred_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No free localhost port found for the web UI.")


def main():
    runtime = BotRuntime(load_settings())
    app = create_app(runtime)
    port = find_free_port()
    server_thread = threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False),
        daemon=True,
    )
    server_thread.start()

    import webview

    webview.create_window("Brawl Stars Auto Join", f"http://127.0.0.1:{port}", width=1440, height=1050)
    webview.start()
    runtime.stop()


if __name__ == "__main__":
    main()
