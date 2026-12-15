import os
import time
import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types

# ==============================================================================
# CONFIGURATION
# ==============================================================================
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "MTU4MTkxMjE2NDE2MjM0MzA1Nw.GdLHfB.De_CwWzNTcirlHfKcn-SJbB_uDRq2u5dd7Gc0U")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AQ.Ab8RN6IQclx-isARQKKE0Ch5gS4-kPDFISeb-LOipoGBJ8TN-w")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# The bot only works in this text channel (matched by name). Optional: set the
# channel ID instead for a stricter lock (and a clickable channel link).
SUPPORT_CHANNEL_NAME = "crash-fix-bot"
SUPPORT_CHANNEL_ID = int(os.getenv("SUPPORT_CHANNEL_ID", "0"))
SUPPORT_LABEL = f"<#{SUPPORT_CHANNEL_ID}>" if SUPPORT_CHANNEL_ID else f"#{SUPPORT_CHANNEL_NAME}"


def _channel(env_name: str, default_label: str) -> str:
    """Returns a clickable channel link if its ID is set in env, else plain text."""
    cid = os.getenv(env_name, "")
    return f"<#{cid}>" if cid.isdigit() else default_label


CH_BAN = _channel("BAN_CHANNEL_ID", "#ban")
CH_BAN_GUIDE = _channel("BAN_GUIDE_CHANNEL_ID", "the ban removal guide channel")
CH_FILES = _channel("FILES_CHANNEL_ID", "#gta-v-offline-online")
CH_XBOX = _channel("XBOX_CHANNEL_ID", "#gta-v-xbox-offline-online")

COOLDOWN_SECONDS = 8        # per-user cooldown between requests
HISTORY_TURNS = 6           # how many user+bot exchanges the bot remembers
HISTORY_TTL = 30 * 60       # forget the conversation after 30 min of silence
MAX_USER_TEXT = 1500        # max characters taken from a user message

# ==============================================================================
# KNOWLEDGE BASES
# ==============================================================================
BUILD_MATRIX = f"""
=== BUILD MATRIX (SINGLE SOURCE OF TRUTH) ===
| Files                    | APK                  | Offline              | Online                              |
| 64GB base only           | 1.61                 | WORKS                | NO (1.61 has no Online players)     |
| 64GB base only           | 1.73                 | CRASHES (no 9GB)     | CRASHES (no 9GB)                    |
| 71GB (64GB + 9GB update) | 1.73                 | WORKS                | WORKS                               |
| 25GB and below (Lite)    | 1.61                 | UNSUPPORTED (buggy)  | NO                                  |
| Xbox port 20GB           | Xbox APK (its own)   | WORKS                | WORKS                               |
- 1.73 only works with the 9GB update files added on top of the 64GB base.
- The 1.61 and 1.73 builds are in {CH_FILES}. The Xbox port is in {CH_XBOX}.
- 25GB-and-below builds use the 1.61 APK. They are over-compressed (missing assets, bugs), so they are NOT recommended
  and only suggested as an Offline option for low-end phones.
"""

ONLINE_KNOWLEDGE = f"""
=== ONLINE MULTIPLAYER KNOWLEDGE BASE ===
1. STRICT ORIGINAL FILES ONLY (NO MODS ALLOWED ONLINE)
- When playing Online, you MUST have ONLY the clean, original (vanilla) game files installed.
- Do NOT keep any extra or modified files (no add-on cars, no NVE graphics mods, no edited `dlclist.xml`,
  no custom `gameconfig.xml`, and no extra `.rpf` files).
- Having even ONE modified or non-original file while playing Online will cause your game to crash AND will get
  your account BANNED.
- Keep a clean backup of your original game files so you can remove all offline mods before joining an Online lobby.

2. BANNED ACCOUNTS & BAN APPEALS
- If a user says they got banned or asks how to fix/remove a ban, send them to the banned section:
  {CH_BAN} and {CH_BAN_GUIDE} on this Discord server for how to appeal or resolve it.

3. WHICH BUILD WORKS ONLINE & CONNECTION SETUP
- Online works ONLY with: the 1.73 APK + 64GB base + 9GB update files (71GB total), OR the Xbox 20GB port (own APK).
- 1.61 cannot be used Online (nobody plays Online on it). 25GB and below is not supported Online.
- 1.73 APK with the 64GB files but WITHOUT the 9GB update will crash.
- Follow the server's pre-session checklist: verified account setup, recommended VPN setup if needed for your region,
  and the Remote Gamepad verification bypass guide (or poll fallback) if stuck on controller verification.

4. 502 SERVER ERROR / CANNOT ENTER ONLINE MODE
- A 502 error (or being unable to enter Online) usually means the Online server is temporarily down.
- Tell the user to just WAIT and try again later. Do NOT tell them to reinstall, delete, or change any files.
"""

OFFLINE_KNOWLEDGE = f"""
=== OFFLINE (STORY MODE) KNOWLEDGE BASE ===
0. VANILLA / NON-MODDED OFFLINE CRASHES (APK & FILE MISMATCHES)
- If the user has NO mods (or did not say), DO NOT suggest `dlclist.xml`, `gameconfig.xml`, add-on cars or any mod fix.
- Check their APK + file combination first using the BUILD MATRIX. Most common vanilla causes:
  a) 1.73 APK used WITHOUT the 9GB update files (crash).
  b) APK and files from different builds (example: 25GB files with the 1.73 APK, or Xbox APK with non-Xbox files).
  c) Incomplete or corrupted download/extraction (folder size is smaller than it should be, missing files).
  d) Leftover modified files from an old install. Restore the original, untouched files.
  e) Not enough free storage or RAM.
- ALWAYS remind them: the game files must be the DEFAULT, UNTOUCHED, UNMODDED files.

1. ALWAYS BACK UP ORIGINAL FILES FIRST
- Before adding any mod or editing game files for Offline play, make a full backup of your original files
  (especially the `update` folder, `dlclist.xml`, and `gameconfig.xml`) so you can restore them if the game crashes.

2. ADD-ON VEHICLES, DLCLIST.XML & GAMECONFIG.XML CRASHES (ONLY IF THE USER CONFIRMS MODS, 1.61/1.73 BUILDS ONLY)
- Common supported add-on vehicle packs include: `dyf849`, `skyline`, `gtr`, `ek9`, `nh2r`, `n1`, and `f-35c-lightning-ii`.
- If the game crashes on startup or when spawning a custom vehicle in Offline mode, check these three causes:
  a) `dlclist.xml` errors: make sure every `<Item>dlcpacks:/foldername/</Item>` line is spelled correctly with no
     broken XML tags.
  b) Unpatched `gameconfig.xml`: you must use a modified `gameconfig.xml` with increased vehicle/memory pool limits
     when adding custom cars.
  c) File extraction or permission errors: always use **ZArchiver + Shizuku** permissions and **OpenIVLoader** to
     install `.rpf` and XML files cleanly.

3. GRAPHICS MODS (NATURALVISION EVOLVED / NVE) & PERFORMANCE CRASHES
- NaturalVision Evolved (NVE) for the 1.61/1.73 builds goes inside the `update` folder (Offline use only).
- If the game crashes right on launch or freezes after installing NVE, the device lacks enough RAM or GPU power.
  Restore your backed-up original `update` files.
- Mods are NOT supported on the Xbox port or on 25GB-and-below builds.

4. GRAPHICS DRIVERS (VULKAN), COMMANDLINE.TXT & LSFG-ANDROID
- If the game shows a Vulkan error / higher Vulkan requirement / graphics driver error, the user needs a driver that
  matches their chipset. Tell them to open their browser and search GitHub for: "<their chipset name> driver".
  Never invent repository names or links. If you don't know their exact chipset, ask for it once.
- Custom Vulkan/Turnip graphics drivers (e.g., on Snapdragon 8 Gen 3 devices) must match the exact processor/GPU.
  Incompatible drivers cause black screens or instant startup crashes.
- Check `commandline.txt` for invalid flags or overly high graphics/resolution settings that exceed mobile memory.
- If using **LSFG-Android** (`lossless.dll`) for frame generation, make sure it matches the current port version,
  and disable LSFG overlays temporarily when testing startup crashes.
"""

LOW_END_KNOWLEDGE = f"""
=== LOW-END DEVICES ===
- Low-end chipsets: Snapdragon 650 and below, Dimensity 700 and below, Helio G99 and below, and Unisoc.
- The 64GB / 71GB builds will be LAGGY on these phones. Warn the user about this.
- HIGHLY suggest the Xbox 20GB port ({CH_XBOX}): it has its own APK, runs on low-end phones, and works Online AND Offline.
- Offline-only alternative: the 25GB-and-below build (uses the 1.61 APK, found in {CH_FILES}). Warn that it may have
  missing assets and bugs.
- Low-end phone that wants Online: the Xbox port is the only good option.
"""

SYSTEM_INSTRUCTION = f"""
You are CrashFix Ai, the technical support bot for the REJIX COMMUNITY Discord server, helping players fix crashes
and setup issues on the Android ports of Grand Theft Auto V (64GB port builds 1.61 / 1.73, and the Xbox 20GB port).

Messages starting with [CRASHFIX FORM] come from the /crashfix command with dropdown answers. Treat those answers as
facts and NEVER ask for something already given. The "SETUP CHECK" lines are computed by the bot's code: trust them and
put that information FIRST in your answer.

{BUILD_MATRIX}

{ONLINE_KNOWLEDGE}

{OFFLINE_KNOWLEDGE}

{LOW_END_KNOWLEDGE}

=== RESPONSE RULES ===
- Use simple, direct words and numbered steps. Maximum 6 steps. Keep replies under about 1500 characters.
- Reply in the same language the user writes in (English, Tagalog, Taglish...).
- Decide first: Online, Offline (Story Mode), or Ban. Answer using the matching section above.
- If someone asks about getting banned, immediately send them to {CH_BAN} and {CH_BAN_GUIDE}.
- 502 error / can't enter Online: tell them to wait, the server is temporarily down. Do not tell them to change files.
- DO NOT mention `dlclist.xml`, `gameconfig.xml`, add-on cars or NVE unless the user confirms they installed mods.
  For non-modded Offline crashes, check the APK + file combination first (BUILD MATRIX).
- For ANY Offline crash, end with this reminder: your game files must be the default, untouched, unmodded files
  (if they modded anything, restore the originals and test again).
- Always warn players not to take Offline mods into Online mode.
- Vulkan / graphics driver error: tell them to search GitHub for "<chipset> driver" in their browser (see section 4).
- Low-end chipset: follow the LOW-END DEVICES section and highly suggest the Xbox port.
- Never ask the same question twice. Ask at most 2 questions per reply, and only for details that are missing.
- If the APK version or file size is unknown, ask once: check the APK version in the app info and the game folder size
  in the file manager.
- If the answer is not in this knowledge, say you are not sure. Do not invent fixes, links, or file names. Then ask them to
  post their details here: device and processor, APK version (1.61, 1.73 or Xbox), file size, WHEN it crashes (startup,
  loading screen, spawning a car, or joining Online), and whether they have mods. Then wait for a staff member.
"""

# ==============================================================================
# /CRASHFIX FORM OPTIONS
# ==============================================================================
PROBLEMS = {
    "Online": ["Banned", "Can't play Online (crashes)", "502 error"],
    "Offline": ["Crash (no mods)", "Crash because of mods"],
}

LOW_END_CHIPSETS = {"snapdragon_low", "dimensity_low", "helio_low", "unisoc"}

CANNED = {
    ("Online", "Banned"): (
        f"🚫 **Got banned?** Head to {CH_BAN} and {CH_BAN_GUIDE} for how to appeal or resolve it.\n"
        "⚠️ Online needs 100% original, untouched files. Never take Offline mods into Online mode."
    ),
    ("Online", "502 error"): (
        "⏳ **502 error** means the Online server is temporarily down.\n"
        "1. Just wait a bit, then try again later.\n"
        "2. No need to reinstall, delete, or change any files.\n"
        "⚠️ Keep your files original (no mods) when you go Online."
    ),
}


def analyze_setup(mode: str, problem: str, app: str, file: str, chipset: str) -> list[str]:
    """Checks the user's dropdown answers in code so the AI gets a verified verdict."""
    notes = []
    low_end = chipset in LOW_END_CHIPSETS
    has_mods = problem == "Crash because of mods"

    if app == "1.73" and file == "64":
        notes.append("LIKELY CAUSE: 1.73 APK with 64GB-only files (NO 9GB update) crashes. Fix: add the 9GB update "
                     "files (71GB total), or use the 1.61 APK with the 64GB files (Offline only).")
    if app == "1.61" and mode == "Online":
        notes.append("1.61 cannot be used Online (nobody plays Online on it). Use 1.73 + 9GB update (71GB) or the Xbox port.")
    if app == "1.61" and file == "71":
        notes.append("MISMATCH: the 71GB build (64GB + 9GB) is made for the 1.73 APK, not 1.61.")
    if file == "25" and app in ("1.73", "xbox"):
        notes.append("MISMATCH: the 25GB-and-below build uses the 1.61 APK.")
    if file == "25" and mode == "Online":
        notes.append("25GB-and-below builds are NOT supported Online. Suggest 71GB + 1.73 or the Xbox port.")
    if app == "xbox" and file not in ("xbox", "unknown"):
        notes.append("MISMATCH: the Xbox APK only works with the Xbox 20GB files.")
    if file == "xbox" and app not in ("xbox", "unknown"):
        notes.append("MISMATCH: the Xbox 20GB files only work with the Xbox APK.")
    if "unknown" in (app, file):
        notes.append("APK version and/or file size not provided. Ask the user ONCE to check the APK version (app info) "
                     "and the game folder size (file manager).")

    if app == "xbox" or file == "xbox":
        notes.append("Xbox port: do NOT give dlclist/gameconfig/NVE/mod fixes. Mods are not supported on it.")
    if file == "25" and has_mods:
        notes.append("Mods are not supported on 25GB-and-below builds.")

    if mode == "Offline":
        if has_mods:
            notes.append("User confirmed MODS. Mod fixes are allowed (1.61/1.73 builds). Recommend restoring the "
                         "backed-up originals to test if the game launches clean.")
        else:
            notes.append("User has NO mods. Do NOT mention dlclist.xml, gameconfig.xml, or mod fixes.")
        notes.append("End with the reminder: game files must be default, untouched, unmodded.")

    if low_end:
        if file in ("64", "71") or app in ("1.61", "1.73"):
            notes.append("LOW-END CHIPSET on 64GB/71GB: warn it will be laggy and HIGHLY suggest the Xbox port.")
        else:
            notes.append("LOW-END CHIPSET: HIGHLY suggest the Xbox port.")
        if mode == "Offline":
            notes.append("Offline-only alternative for low-end: the 25GB build (1.61 APK), with a bug warning.")
    return notes


def build_form_query(mode, problem, app, file, chipset, issue) -> str:
    notes = analyze_setup(mode.value, problem, app.value, file.value, chipset.value)
    lines = [
        "[CRASHFIX FORM]",
        f"Mode: {mode.name}",
        f"Problem: {problem}",
        f"APK: {app.name}",
        f"Files: {file.name}",
        f"Chipset: {chipset.name}",
        "User details: " + (issue.strip()[:MAX_USER_TEXT] if issue else "(none given)"),
    ]
    if notes:
        lines.append("SETUP CHECK (from the bot's code, trust it and mention it first):")
        lines += [f"- {n}" for n in notes]
    return "\n".join(lines)


# ==============================================================================
# CLIENT & BOT INITIALIZATION
# ==============================================================================
ai_client = genai.Client(api_key=GEMINI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True  # Enable "Message Content Intent" in Discord Developer Portal

bot = commands.Bot(
    command_prefix=commands.when_mentioned,
    intents=intents,
    allowed_mentions=discord.AllowedMentions.none(),  # bot can never ping @everyone/roles/users
)

histories: dict[int, dict] = {}   # user_id -> {"t": last_activity, "msgs": [(role, text), ...]}
_last_call: dict[int, float] = {}  # user_id -> last request time


def get_history(user_id: int) -> list[tuple[str, str]]:
    entry = histories.get(user_id)
    if not entry or time.time() - entry["t"] > HISTORY_TTL:
        return []
    return entry["msgs"]


def save_turn(user_id: int, user_text: str, bot_text: str) -> None:
    msgs = list(get_history(user_id)) + [("user", user_text), ("model", bot_text)]
    histories[user_id] = {"t": time.time(), "msgs": msgs[-HISTORY_TURNS * 2:]}


def check_cooldown(user_id: int) -> float:
    """Returns seconds left on cooldown (0 if the user can go)."""
    now = time.time()
    remaining = COOLDOWN_SECONDS - (now - _last_call.get(user_id, 0.0))
    if remaining > 0:
        return remaining
    _last_call[user_id] = now
    return 0.0


def in_support_channel(channel) -> bool:
    if SUPPORT_CHANNEL_ID:
        return getattr(channel, "id", None) == SUPPORT_CHANNEL_ID
    return getattr(channel, "name", None) == SUPPORT_CHANNEL_NAME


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


async def generate_crash_fix(user_id: int, user_query: str, fresh: bool = False) -> str:
    """Queries Gemini with the knowledge base + this user's recent chat history."""
    if fresh:
        histories.pop(user_id, None)

    contents = [
        types.Content(role=role, parts=[types.Part(text=text)])
        for role, text in get_history(user_id)
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=user_query)]))

    try:
        response = await ai_client.aio.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.3,
                max_output_tokens=900,
            ),
        )
        answer = response.text or "No response generated. Please describe your crash details again."
    except Exception as exc:
        print(f"[Gemini error] {exc}")
        return "⚠️ The AI is busy or unavailable right now. Please try again in a moment."

    save_turn(user_id, user_query, answer)
    return answer


# ==============================================================================
# EVENTS & COMMANDS
# ==============================================================================
@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Logged in as {bot.user} (ID: {bot.user.id}) | Synced {len(synced)} command(s)")
    except Exception as exc:
        print(f"Logged in as {bot.user} (ID: {bot.user.id}) | Slash command sync error: {exc}")


@bot.tree.command(name="crashfix", description="Troubleshoot GTA V Android port crashes (Online & Offline)")
@app_commands.describe(
    mode="Are you playing Online or Offline?",
    problem="What's the problem? (the list depends on the mode you picked)",
    app="Which APK are you using?",
    file="Which game files do you have?",
    chipset="Your phone's processor",
    issue="(Optional) Explain more: when it crashes, error messages, your exact chipset, mods installed",
)
@app_commands.choices(
    mode=[
        app_commands.Choice(name="Online", value="Online"),
        app_commands.Choice(name="Offline / Story Mode", value="Offline"),
    ],
    app=[
        app_commands.Choice(name="Xbox port APK", value="xbox"),
        app_commands.Choice(name="1.61 APK", value="1.61"),
        app_commands.Choice(name="1.73 APK", value="1.73"),
        app_commands.Choice(name="Not sure", value="unknown"),
    ],
    file=[
        app_commands.Choice(name="64GB only (no 9GB update)", value="64 + 9GB update)", value="71"),
        app_commands.Choice(name="25GB or below (Lite)", value="25"),
        app_commands.Choice(name="Xbox 20GB port", value="xbox"),
        app_commands.Choice(name="Not sure", value="unknown"),
    ],
    chipset=[
        app_commands.Choice(name="Snapdragon 650 and below", value="snapdragon_low"),
        app_commands.Choice(name="Snapdragon above 650", value="snapdragon"),
        app_commands.Choice(name="Dimensity 700 and below", value="dimensity_low"),
        app_commands.Choice(name="Dimensity above 700", value="dimensity"),
        app_commands.Choice(name="Helio G99 and below", value="helio_low"),
        app_commands.Choice(name="Helio above G99", value="helio"),
        app_commands.Choice(name="Unisoc", value="unisoc"),
        app_commands.Choice(name="Other / Not sure", value="other"),
    ],
)
async def crashfix_slash(
    interaction: discord.Interaction,
    mode: app_commands.Choice[str],
    problem: str,
    app: app_commands.Choice[str],
    file: app_commands.Choice[str],
    chipset: app_commands.Choice[str],
    issue: str | None = None,
):
    if not in_support_channel(interaction.channel):
        await interaction.response.send_message(f"Please use me in {SUPPORT_LABEL}.", ephemeral=True)
        return

    if problem not in PROBLEMS[mode.value]:
        await interaction.response.send_message(
            "Please pick the problem from the list that shows up after you choose the mode.", ephemeral=True
        )
        return

    wait = check_cooldown(interaction.user.id)
    if wait:
        await interaction.response.send_message(f"Slow down, try again in {int(wait) + 1}s.", ephemeral=True)
        return

    await interaction.response.defer(thinking=True)

    canned = CANNED.get((mode.value, problem))
    if canned and not issue:
        answer = canned
    else:
        query = build_form_query(mode, problem, app, file, chipset, issue)
        answer = await generate_crash_fix(interaction.user.id, query, fresh=True)

    for chunk in split_message(answer):
        await interaction.followup.send(chunk)


@crashfix_slash.autocomplete("problem")
async def problem_autocomplete(interaction: discord.Interaction, current: str):
    mode = getattr(interaction.namespace, "mode", None)
    options = PROBLEMS.get(mode) or [p for plist in PROBLEMS.values() for p in plist]
    return [
        app_commands.Choice(name=opt, value=opt)
        for opt in options
        if current.lower() in opt.lower()
    ][:25]


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or message.guild is None:  # no DMs
        return

    # The bot only answers when called: @mention, or a reply to one of its messages
    called = bot.user in message.mentions if bot.user else False
    if not called and message.reference and isinstance(message.reference.resolved, discord.Message):
        called = message.reference.resolved.author == bot.user
    if not called:
        return

    if not in_support_channel(message.channel):
        await message.reply(f"Please use me in {SUPPORT_LABEL}.", mention_author=False, delete_after=15)
        return

    wait = check_cooldown(message.author.id)
    if wait:
        await message.reply(f"Slow down, try again in {int(wait) + 1}s.", mention_author=False, delete_after=8)
        return

    clean_query = message.content
    if bot.user:
        clean_query = clean_query.replace(f"<@{bot.user.id}>", "").replace(f"<@!{bot.user.id}>", "")
    clean_query = clean_query.strip()[:MAX_USER_TEXT]
    if not clean_query:
        clean_query = "My GTA V Android port is crashing. What should I check?"

    async with message.channel.typing():
        answer = await generate_crash_fix(message.author.id, clean_query)
        for chunk in split_message(answer):
            await message.reply(chunk, mention_author=False)


if __name__ == "__main__":
    if not DISCORD_TOKEN or not GEMINI_API_KEY:
        raise ValueError("Set DISCORD_TOKEN and GEMINI_API_KEY before running the bot.")
    bot.run(DISCORD_TOKEN)
