import os
import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types

# ==============================================================================
# CONFIGURATION
# ==============================================================================
# Replace with your tokens or set them as environment variables
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "MTU4MTkxMjE2NDE2MjM0MzA1Nw.GdLHfB.De_CwWzNTcirlHfKcn-SJbB_uDRq2u5dd7Gc0U")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6IQclx-isARQKKE0Ch5gS4-kPDFISeb-LOipoGBJ8TN-w")

# Optional: Set a specific channel ID where the bot replies to every message.
# Leave as 0 to make the bot reply only when @mentioned, via /crashfix, or in DMs.
SUPPORT_CHANNEL_ID = int(os.getenv("SUPPORT_CHANNEL_ID", "0"))

# Gemini model to use
GEMINI_MODEL = "gemini-3.5-flash-lite"

# ==============================================================================
# SEPARATED KNOWLEDGE BASES: ONLINE VS. OFFLINE (GTA V 64GB ANDROID PORT)
# ==============================================================================
ONLINE_KNOWLEDGE = """
=== ONLINE MULTIPLAYER KNOWLEDGE BASE ===
1. STRICT ORIGINAL FILES ONLY (NO MODS ALLOWED ONLINE)
- When playing Online, you MUST have ONLY the clean, original (vanilla) game files installed.
- Do NOT keep any extra or modified files (no add-on cars, no NVE graphics mods, no edited `dlclist.xml`, no custom `gameconfig.xml`, and no extra `.rpf` files).
- Having even ONE modified or non-original file while playing Online will cause your game to crash AND will get your account BANNED.
- Keep a clean backup of your original game files so you can remove all offline mods before joining an Online lobby.

2. BANNED ACCOUNTS & BAN APPEALS
- If a user says they got banned or asks how to fix/remove a ban, refer them directly to the **banned section (`#ban` channel and the ban removal guide channel)** on this Discord server for instructions on how to appeal or resolve their ban.

3. REQUIRED BUILD & ONLINE CONNECTION SETUP
- You must use the latest **Update 1.7.3** APK together with the matching 9GB update files and base 64GB game files. Outdated versions (1.7 or older) cause crashes, desyncs, and automatic bans.
- Follow the server's pre-session checklist: verified account setup, recommended VPN setup if needed for your region, and the Remote Gamepad verification bypass guide (or poll fallback) if stuck on controller verification.
"""

OFFLINE_KNOWLEDGE = """
=== OFFLINE (STORY MODE) KNOWLEDGE BASE ===
1. ALWAYS BACK UP ORIGINAL FILES FIRST
- Before adding any mod or editing game files for Offline play, make a full backup of your original files (especially the `update` folder, `dlclist.xml`, and `gameconfig.xml`) so you can restore them if the game crashes.

2. ADD-ON VEHICLES, DLCLIST.XML & GAMECONFIG.XML CRASHES
- Common supported add-on vehicle packs include: `dyf849`, `skyline`, `gtr`, `ek9`, `nh2r`, `n1`, and `f-35c-lightning-ii`.
- If the game crashes on startup or when spawning a custom vehicle in Offline mode, check these three causes:
  a) `dlclist.xml` errors: Make sure every `<Item>dlcpacks:/foldername/</Item>` line is spelled correctly with no broken XML tags.
  b) Unpatched `gameconfig.xml`: You must use a modified `gameconfig.xml` with increased vehicle/memory pool limits when adding custom cars.
  c) File extraction or permission errors: Always use **ZArchiver + Shizuku** permissions and **OpenIVLoader** to install `.rpf` and XML files cleanly.

3. GRAPHICS MODS (NATURALVISION EVOLVED / NVE) & PERFORMANCE CRASHES
- NaturalVision Evolved (NVE) for Update 1.7 goes inside the `update` folder (Offline use only).
- If the game crashes right on launch or freezes after installing NVE, your device lacks enough RAM or GPU power—restore your backed-up original `update` files.

4. GRAPHICS DRIVERS, COMMANDLINE.TXT & LSFG-ANDROID
- Custom Vulkan/Turnip graphics drivers (e.g., on Snapdragon 8 Gen 3 devices) must match your exact processor/GPU. Incompatible drivers cause black screens or instant startup crashes.
- Check `commandline.txt` for invalid flags or overly high graphics/resolution settings that exceed mobile memory limits.
- If using **LSFG-Android** (`lossless.dll`) for frame generation, make sure it matches your current port version, and disable LSFG overlays temporarily when testing startup crashes.
"""

SYSTEM_INSTRUCTION = f"""
You are CrashFix Ai, the technical support bot for the REJIX COMMUNITY Discord server, helping players fix crashes and setup issues on the 64GB Android port of Grand Theft Auto V (Update 1.7 / 1.7.3).

First determine whether the user is playing **Online** or **Offline (Story Mode)**, or asking about a **Ban**, and answer using the matching section below:

{ONLINE_KNOWLEDGE}

{OFFLINE_KNOWLEDGE}

=== RESPONSE RULES ===
- Use simple, direct, easy-to-understand words and numbered steps.
- Always warn players not to take Offline mods into Online mode.
- If someone asks about getting banned, immediately direct them to the server's **banned section (`#ban` channel)**.
- If the user gives very few details, give the top likely fixes first and ask:
  1) Are you playing **Online** or **Offline (Story Mode)**?
  2) What is your **device model / processor** (e.g., Snapdragon 8 Gen 3)?
  3) What **game version** are you on (1.7 or 1.7.3)?
  4) **When** does it crash (startup, loading screen, spawning a car, or joining online) and **what mods** are installed?
"""

# ==============================================================================
# CLIENT & BOT INITIALIZATION
# ==============================================================================
ai_client = genai.Client(api_key=GEMINI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True  # Enable "Message Content Intent" in Discord Developer Portal

bot = commands.Bot(command_prefix="!", intents=intents)


def split_message(text: str, limit: int = 1900) -> list[str]:
    """Splits long responses into Discord-safe chunks under 2000 characters."""
    if len(text) <= limit:
        return [text]
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(text[:split_at].strip())
        text = text[split_at:].strip()
    return chunks


async def generate_crash_fix(user_query: str) -> str:
    """Queries Gemini using the separated Online and Offline GTA V knowledge bases."""
    try:
        response = await ai_client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=user_query,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.3,
            ),
        )
        return response.text or "No response generated. Please describe your crash details again."
    except Exception as exc:
        return f"Error contacting AI service: `{exc}`"


@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Logged in as {bot.user} (ID: {bot.user.id}) | Synced {len(synced)} command(s)")
    except Exception as exc:
        print(f"Logged in as {bot.user} (ID: {bot.user.id}) | Slash command sync error: {exc}")


@bot.tree.command(name="crashfix", description="Troubleshoot GTA V Android port crashes (Online & Offline)")
@app_commands.describe(
    mode="Select whether your issue happens in Online or Offline mode",
    issue="Describe when your game crashes, your build version, and any installed mods",
)
@app_commands.choices(
    mode=[
        app_commands.Choice(name="Online Multiplayer", value="Online"),
        app_commands.Choice(name="Offline / Story Mode", value="Offline"),
        app_commands.Choice(name="Ban / Account Issue", value="Ban"),
    ]
)
async def crashfix_slash(interaction: discord.Interaction, mode: app_commands.Choice[str], issue: str):
    await interaction.response.defer(thinking=True)
    formatted_query = f"[Mode: {mode.value}] {issue}"
    answer = await generate_crash_fix(formatted_query)
    chunks = split_message(answer)
    await interaction.followup.send(chunks[0])
    for chunk in chunks[1:]:
        await interaction.channel.send(chunk)


@bot.command(name="crashfix")
async def crashfix_prefix(ctx: commands.Context, *, issue: str):
    async with ctx.typing():
        answer = await generate_crash_fix(issue)
        for chunk in split_message(answer):
            await ctx.reply(chunk, mention_author=False)


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    await bot.process_commands(message)

    # Ignore prefix commands already handled above
    if message.content.startswith("!crashfix"):
        return

    is_dm = isinstance(message.channel, discord.DMChannel)
    is_mentioned = bot.user in message.mentions if bot.user else False
    is_support_channel = (SUPPORT_CHANNEL_ID != 0 and message.channel.id == SUPPORT_CHANNEL_ID)

    if is_dm or is_mentioned or is_support_channel:
        clean_query = message.content
        if bot.user:
            clean_query = clean_query.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "").strip()

        if not clean_query:
            clean_query = "My GTA V Android port is crashing. What should I check?"

        async with message.channel.typing():
            answer = await generate_crash_fix(clean_query)
            for chunk in split_message(answer):
                await message.reply(chunk, mention_author=False)


if __name__ == "__main__":
    if DISCORD_TOKEN == "YOUR_DISCORD_BOT_TOKEN" or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        raise ValueError("Set DISCORD_TOKEN and GEMINI_API_KEY before running bot-v2.py.")
    bot.run(DISCORD_TOKEN)
  
