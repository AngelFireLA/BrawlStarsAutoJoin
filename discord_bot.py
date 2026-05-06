import discord
import re
from urllib.parse import urlparse, parse_qs

URL_RE = re.compile(r"https?://[^\s<>'\"]+")
BARE_CODE_RE = re.compile(r"(?<![A-Za-z0-9])#?([A-Z0-9]{6,12})(?![A-Za-z0-9])")


def extract_brawl_team_codes(text: str) -> list[str]:
    """
    Extract Brawl Stars team codes from:
    - invite links: https://link.brawlstars.com/invite/gameroom/en/?tag=XEUTCEHR
    - raw codes: XEUTCEHR
    - hash-prefixed codes: #XEUTCEHR

    Returns unique codes in order.
    """
    found: list[str] = []
    seen: set[str] = set()

    def add(code: str) -> None:
        code = code.strip().upper()
        if code and code not in seen:
            seen.add(code)
            found.append(code)

    # 1) Extract tag=... from Brawl Stars invite links
    for match in URL_RE.finditer(text):
        url = match.group(0).rstrip(".,;!?)")
        parsed = urlparse(url)

        if parsed.netloc.lower() == "link.brawlstars.com" and parsed.path.lower().startswith("/invite/gameroom/"):
            query = parse_qs(parsed.query)
            for tag in query.get("tag", []):
                add(tag)

    # 2) Extract standalone codes like XEUTCEHR or #XEUTCEHR
    for match in BARE_CODE_RE.finditer(text):
        add(match.group(1))

    return found


def start_bot(token, GUILD_ID, CHANNELS_IDS_TO_MONITOR, team_codes_queue):
    client = discord.Client()

    @client.event
    async def on_ready():
        print(f'Logged in as {client.user}')

    @client.event
    async def on_message(message):
        if message.author == client.user:
            return

        if message.guild and message.guild.id == GUILD_ID and message.channel.id in CHANNELS_IDS_TO_MONITOR:
            team_codes = extract_brawl_team_codes(message.content)
            if team_codes:
                print(f"Extracted team codes from message: {team_codes}")
                team_codes_queue.clear()
                team_codes_queue.append(team_codes[-1])

    client.run(token)