# Brawl Stars Auto Join

A desktop automation tool that watches selected Discord channels for Brawl Stars team invites and joins them automatically through an Android emulator.

The app provides a local control panel for configuration, live status, queued team codes, and start/stop controls. Emulator interaction is handled through ADB and scrcpy, while OpenCV identifies the current in-game screen.

## Features

- Detects team codes in Brawl Stars invite links, plain codes, and `#`-prefixed codes
- Monitors selected Discord server channels
- Connects to a local Android emulator over ADB
- Automatically navigates the lobby and joins queued teams
- Handles common screens such as pop-ups, the shop, and Star Drops
- Sends a configurable message after joining a team
- Includes a local desktop dashboard with live status and error reporting
- Saves settings locally in `.env`

## Requirements

- Windows
- Python 3.10 or newer
- Git, required to install the scrcpy client dependency
- An Android emulator with:
  - Brawl Stars installed and signed in
  - ADB enabled
  - A landscape resolution of `1920x1080` recommended
  - Display density set to `280 DPI`
- A Discord account able to view the configured server and channels

## Installation

1. Clone the repository and enter the project directory:

   ```powershell
   git clone https://github.com/AngelFireLA/BrawlStarsAutoJoin.git
   cd BrawlStarsAutoJoin
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install the dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

## Configuration

Configuration can be entered directly in the app. It is saved to a local `.env` file, which is excluded from Git.

| Setting | Description | Default |
| --- | --- | --- |
| Account token | Discord account token used by the listener | Required |
| Guild ID | ID of the Discord server to monitor | Required |
| Channel IDs | Comma-separated IDs of channels to monitor | Required |
| Emulator port | Local ADB port exposed by the emulator | `5037` |
| State check cooldown | Seconds between screen-state checks | `1.0` |
| Team message | Message sent after joining a team | `hi` |
| Message amount | Number of times the message is sent | `3` |
| Message cooldown | Seconds before another message cycle | `8.0` |

You may also create `.env` manually:

```dotenv
ACCOUNT_TOKEN=your_discord_account_token
GUILD_ID=123456789012345678
CHANNELS_IDS=123456789012345678,234567890123456789
EMULATOR_PORT=5037
STATE_CHECK_COOLDOWN=1.0
TEAM_MESSAGE=hi
TEAM_MESSAGE_TIMES=3
TEAM_MESSAGE_COOLDOWN=8.0
```

To copy Discord server and channel IDs, enable **Developer Mode** in Discord, right-click the server or channel, and select **Copy ID**.

> [!CAUTION]
> Never commit or share your `.env` file or Discord token. This project uses a user-account client (`discord.py-self`). Automating a Discord user account may violate Discord's Terms of Service and can put the account at risk. Use it only if you understand and accept that risk.

## Emulator setup

1. Start the emulator and open Brawl Stars.
2. Enable the emulator's ADB or Android debugging option.
3. Note its local ADB port and enter it in the app.
4. Set the emulator to landscape mode with a resolution of `1920x1080` and a display density of `280 DPI`. These settings give the most reliable image matching and click positioning.

The app first checks existing ADB devices. If none are connected, it tries the configured port and several common emulator ports on `127.0.0.1`.

## Usage

Start the application:

```powershell
python main.py
```

Then:

1. Enter the Discord and emulator settings.
2. Select **Save settings**.
3. Ensure Brawl Stars is open in the emulator.
4. Select **Start bot**.
5. Send a team invite link or team code in one of the monitored channels.

When a valid code is detected, the latest code is queued. From the Brawl Stars lobby, the automation opens the team-code dialog, enters the code, attempts to join, and sends the configured team message.

Settings become locked once the Discord listener starts. Restart the application to change them.

## Troubleshooting

### No ADB devices found

- Confirm that the emulator is running and Android debugging is enabled.
- Verify the emulator's ADB port in the app.
- Check the connection with `adb devices` if ADB is installed separately.

### No frame received from scrcpy

- Keep the emulator running and unlocked.
- Restart the emulator, then restart the application.
- Make sure another program is not occupying or interrupting the ADB connection.

### Team codes are not detected

- Confirm the Guild ID and Channel IDs are correct.
- Make sure the Discord account can read the selected channels.
- Use a Brawl Stars invite link or a standalone 6–12 character uppercase alphanumeric code.
- Check the error panel in the desktop UI for authentication or connection errors.

### Clicks miss UI elements

- Set the emulator resolution to `1920x1080` in landscape mode and its display density to `280 DPI`.
- Ensure Brawl Stars display scaling and UI placement are unchanged.
- Verify that no emulator overlays cover the game.

## Project structure

```text
.
├── main.py                 # Runtime, settings, automation loop, and desktop UI startup
├── discord_bot.py          # Discord listener and team-code extraction
├── window_controller.py    # ADB/scrcpy emulator control
├── state_finder.py         # OpenCV screen-state detection
├── images/                 # Image-matching templates
├── web_ui/                 # Flask dashboard, styles, and browser scripts
└── requirements.txt        # Python dependencies
```

## Disclaimer

This is an unofficial community project and is not affiliated with, endorsed by, or sponsored by Supercell or Discord. Brawl Stars and related assets are trademarks of Supercell Oy.
