import threading
from discord_bot import start_bot
from dotenv import load_dotenv
import os
import time
from state_finder import get_state, quit_shop, click_star_drop, close_pop_up
from window_controller import WindowController
load_dotenv()
BOT_TOKEN = os.getenv("ACCOUNT_TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))
CHANNELS_IDS_TO_MONITOR = [int(c_id.strip()) for c_id in os.getenv("CHANNELS_IDS").split(",")]
EMULATOR_PORT = 5037
STATE_CHECK_COOLDOWN = 1
team_codes = []

def join_team(wc):
    if not team_codes:
        return
    team_code = team_codes.pop(0)
    wc.click(1415*wc.width_ratio, 575*wc.height_ratio)
    time.sleep(0.3)
    wc.click(1280 * wc.width_ratio, 1000 * wc.height_ratio)
    time.sleep(0.3)
    wc.click(1280 * wc.width_ratio, 820 * wc.height_ratio)
    time.sleep(0.3)
    wc.click(970 * wc.width_ratio, 380 * wc.height_ratio)
    time.sleep(0.3)
    wc.keys_down(["backspace"]*10, maintain=False)
    time.sleep(0.1)
    wc.keys_down(list(team_code), maintain=False)
    time.sleep(0.1)
    wc.click(970 * wc.width_ratio, 590 * wc.height_ratio)
    print(f"Attempted to join team with code {team_code}")
    time.sleep(3)

def main():

    bot_thread = threading.Thread(target=start_bot, args=(BOT_TOKEN, GUILD_ID, CHANNELS_IDS_TO_MONITOR, team_codes), daemon=True)
    bot_thread.start()
    time.sleep(5)
    print("Starting main loop")
    time_since_last_state_check = time.time()
    current_state = "unknown"
    window_controller = WindowController(EMULATOR_PORT)
    state_actions = {
        'shop': lambda: quit_shop(window_controller),
        'popup': lambda: close_pop_up(window_controller),
        'lobby': lambda: join_team(window_controller),
        'in_team': lambda: 0,
        'star_drop_regular': lambda: click_star_drop(window_controller, "regular"),
        'star_drop_angelic': lambda: click_star_drop(window_controller, "angelic"),
        'star_drop_demonic': lambda: click_star_drop(window_controller, "demonic"),
    }

    while True:
        screenshot = window_controller.screenshot()
        if time.time() - time_since_last_state_check >= STATE_CHECK_COOLDOWN:
            new_state = get_state(screenshot)
            if new_state != current_state:
                print(f"State changed: {current_state} -> {new_state}")
                current_state = new_state
            state_actions[current_state]()
            time_since_last_state_check = time.time()
        time.sleep(0.1)
main()