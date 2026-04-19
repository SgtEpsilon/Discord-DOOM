"""
DOOM Discord Bot
Plays DOOM in a Discord channel using doomgeneric for headless rendering.
Players control the game via emoji reactions.

Requirements:
- doomgeneric compiled (see README.md)
- A DOOM WAD file (doom1.wad shareware or full)
- Python packages: discord.py, Pillow
"""

import discord
import asyncio
from dotenv import load_dotenv
load_dotenv()
import subprocess
import os
import time
import struct
import mmap
import signal
import sys
from pathlib import Path
from PIL import Image
import io
import tempfile
import threading

# ─────────────────────────────────────────────
# CONFIG — edit these before running
# ─────────────────────────────────────────────
BOT_TOKEN = os.environ.get("DISCORD_TOKEN", "YOUR_BOT_TOKEN_HERE")
DOOM_BINARY = os.environ.get("DOOM_BINARY", "./doomgeneric/doomgeneric")
WAD_PATH = os.environ.get("WAD_PATH", "./doom1.wad")

# How often to post a new frame (seconds). Discord rate-limits edits to ~2/s.
FRAME_INTERVAL = 0.5

# Render resolution (doomgeneric default is 320x200, we scale up)
DOOM_WIDTH = 320
DOOM_HEIGHT = 200
DISPLAY_SCALE = 3  # Final image: 960x600

# Shared memory file for frames from doomgeneric
SHM_PATH = "/tmp/doom_shm"
SHM_SIZE = DOOM_WIDTH * DOOM_HEIGHT * 4 + 4  # RGBA pixels + 4-byte frame counter

# ─────────────────────────────────────────────
# EMOJI → DOOM KEYCODE MAPPING
# ─────────────────────────────────────────────
# doomgeneric uses KEY_* constants; we send them via stdin pipe
DOOM_KEY_LEFT     = b'\x02'   # KEY_LEFTARROW
DOOM_KEY_RIGHT    = b'\x03'   # KEY_RIGHTARROW
DOOM_KEY_UP       = b'\x01'   # KEY_UPARROW (move forward)
DOOM_KEY_DOWN     = b'\x04'   # KEY_DOWNARROW (move backward)
DOOM_KEY_FIRE     = b' '      # Space = fire
DOOM_KEY_USE      = b'e'      # e = use/open
DOOM_KEY_STRAFE_L = b','      # , = strafe left
DOOM_KEY_STRAFE_R = b'.'      # . = strafe right
DOOM_KEY_ENTER    = b'\r'
DOOM_KEY_ESC      = b'\x1b'

EMOJI_MAP = {
    "⬆️":  ("Move Forward",   DOOM_KEY_UP),
    "⬇️":  ("Move Backward",  DOOM_KEY_DOWN),
    "⬅️":  ("Turn Left",      DOOM_KEY_LEFT),
    "➡️":  ("Turn Right",     DOOM_KEY_RIGHT),
    "🔫":  ("Fire",           DOOM_KEY_FIRE),
    "🚪":  ("Use/Open",       DOOM_KEY_USE),
    "↖️":  ("Strafe Left",    DOOM_KEY_STRAFE_L),
    "↗️":  ("Strafe Right",   DOOM_KEY_STRAFE_R),
    "✅":  ("Select/Enter",   DOOM_KEY_ENTER),
    "❌":  ("Escape/Menu",    DOOM_KEY_ESC),
}

CONTROL_EMOJIS = list(EMOJI_MAP.keys())

# ─────────────────────────────────────────────
# INTENTS
# ─────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True

client = discord.Client(intents=intents)

# ─────────────────────────────────────────────
# GLOBAL STATE
# ─────────────────────────────────────────────
doom_process: subprocess.Popen | None = None
game_channel: discord.TextChannel | None = None
game_message: discord.Message | None = None
frame_task: asyncio.Task | None = None
last_frame_counter = -1
is_running = False


# ─────────────────────────────────────────────
# SHM HELPERS
# ─────────────────────────────────────────────
def read_frame_from_shm() -> Image.Image | None:
    """Read the latest DOOM frame from shared memory."""
    if not os.path.exists(SHM_PATH):
        return None
    try:
        with open(SHM_PATH, "rb") as f:
            data = f.read(SHM_SIZE)
        if len(data) < SHM_SIZE:
            return None
        frame_counter = struct.unpack_from("<I", data, 0)[0]
        pixel_data = data[4:]
        img = Image.frombytes("RGBA", (DOOM_WIDTH, DOOM_HEIGHT), pixel_data)
        img = img.resize(
            (DOOM_WIDTH * DISPLAY_SCALE, DOOM_HEIGHT * DISPLAY_SCALE),
            Image.NEAREST,
        )
        return img, frame_counter
    except Exception:
        return None


def image_to_bytes(img: Image.Image) -> bytes:
    """Convert PIL image to PNG bytes."""
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    buf.seek(0)
    return buf.read()


def add_hud_overlay(img: Image.Image) -> Image.Image:
    """Add a semi-transparent control reference strip at the bottom."""
    from PIL import ImageDraw, ImageFont
    overlay = img.copy().convert("RGBA")
    draw = ImageDraw.Draw(overlay)
    w, h = overlay.size
    # Dark strip at bottom
    strip_h = 28
    draw.rectangle([(0, h - strip_h), (w, h)], fill=(0, 0, 0, 180))
    controls = "⬆️Fwd  ⬇️Back  ⬅️TurnL  ➡️TurnR  🔫Fire  🚪Use  ↖️StrafeL  ↗️StrafeR"
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 11)
    except Exception:
        font = ImageFont.load_default()
    draw.text((8, h - strip_h + 7), controls, fill=(255, 220, 0, 255), font=font)
    return Image.alpha_composite(overlay, overlay).convert("RGB")


# ─────────────────────────────────────────────
# DOOM PROCESS
# ─────────────────────────────────────────────
def start_doom():
    """Launch doomgeneric as a subprocess."""
    global doom_process
    if doom_process is not None:
        return

    # Clean up old shm
    if os.path.exists(SHM_PATH):
        os.remove(SHM_PATH)

    cmd = [DOOM_BINARY, "-iwad", WAD_PATH, "-nomusic", "-nosound"]
    doom_process = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "DOOM_SHM_PATH": SHM_PATH},
    )
    print(f"[DOOM] Started PID {doom_process.pid}")


def stop_doom():
    """Kill the DOOM process."""
    global doom_process, is_running
    is_running = False
    if doom_process:
        doom_process.terminate()
        try:
            doom_process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            doom_process.kill()
        doom_process = None
    if os.path.exists(SHM_PATH):
        os.remove(SHM_PATH)
    print("[DOOM] Stopped.")


def send_key(key_bytes: bytes):
    """Send a keypress to the DOOM process stdin."""
    if doom_process and doom_process.poll() is None:
        try:
            doom_process.stdin.write(key_bytes + b'\n')
            doom_process.stdin.flush()
        except (BrokenPipeError, OSError):
            pass


# ─────────────────────────────────────────────
# DISCORD EVENTS
# ─────────────────────────────────────────────
@client.event
async def on_ready():
    print(f"[BOT] Logged in as {client.user}")
    print("[BOT] Use !doom in a channel to start playing!")


@client.event
async def on_message(message: discord.Message):
    global game_channel, game_message, frame_task, is_running

    if message.author.bot:
        return

    content = message.content.strip().lower()

    # ── !doom ────────────────────────────────
    if content == "!doom":
        if is_running:
            await message.channel.send("⚠️ DOOM is already running! Use `!killdoom` to stop it first.")
            return

        if not Path(DOOM_BINARY).exists():
            await message.channel.send(
                "❌ **doomgeneric binary not found!**\n"
                f"Expected at: `{DOOM_BINARY}`\n"
                "See the README for build instructions."
            )
            return

        if not Path(WAD_PATH).exists():
            await message.channel.send(
                "❌ **WAD file not found!**\n"
                f"Expected at: `{WAD_PATH}`\n"
                "Get the free shareware `doom1.wad` or provide your own."
            )
            return

        await message.channel.send(
            "🎮 **DOOM IS LOADING...** Give it 3 seconds to start up."
        )

        game_channel = message.channel
        is_running = True
        start_doom()

        await asyncio.sleep(3)  # Let DOOM initialize

        # Post the first frame
        result = read_frame_from_shm()
        if result is None:
            await message.channel.send(
                "❌ Couldn't read a frame from DOOM. "
                "Make sure doomgeneric is patched to write to `$DOOM_SHM_PATH`. See README."
            )
            stop_doom()
            is_running = False
            return

        img, _ = result
        img = add_hud_overlay(img)
        png = image_to_bytes(img)

        embed = discord.Embed(
            title="🔱 DOOM — Community Play",
            description=(
                "**React below to control the game!**\n"
                "⬆️ Forward · ⬇️ Back · ⬅️ Turn Left · ➡️ Turn Right\n"
                "🔫 Fire · 🚪 Use · ↖️ Strafe L · ↗️ Strafe R · ✅ Enter · ❌ Esc"
            ),
            color=0xFF3300,
        )
        embed.set_footer(text="Type !killdoom to stop | !doom to start")

        game_message = await message.channel.send(
            embed=embed,
            file=discord.File(io.BytesIO(png), filename="doom.png"),
        )

        # Add control reactions
        for emoji in CONTROL_EMOJIS:
            try:
                await game_message.add_reaction(emoji)
            except Exception:
                pass

        # Start frame loop
        frame_task = asyncio.create_task(frame_loop())

    # ── !killdoom ────────────────────────────
    elif content == "!killdoom":
        if not is_running:
            await message.channel.send("ℹ️ DOOM isn't running.")
            return
        if frame_task:
            frame_task.cancel()
        stop_doom()
        game_channel = None
        game_message = None
        await message.channel.send("💀 **DOOM has been stopped.** `!doom` to play again.")

    # ── !doomhelp ────────────────────────────
    elif content == "!doomhelp":
        embed = discord.Embed(
            title="DOOM Bot Commands",
            color=0xFF3300,
        )
        embed.add_field(name="!doom", value="Start DOOM in this channel", inline=False)
        embed.add_field(name="!killdoom", value="Stop the running game", inline=False)
        embed.add_field(name="!doomhelp", value="Show this help", inline=False)
        embed.add_field(
            name="Controls (react to the game message)",
            value="\n".join(f"{e} → {name}" for e, (name, _) in EMOJI_MAP.items()),
            inline=False,
        )
        await message.channel.send(embed=embed)


@client.event
async def on_reaction_add(reaction: discord.Reaction, user: discord.User):
    """Handle emoji reactions as DOOM inputs."""
    if user.bot:
        return
    if game_message is None or reaction.message.id != game_message.id:
        return

    emoji = str(reaction.emoji)
    if emoji in EMOJI_MAP:
        name, key = EMOJI_MAP[emoji]
        send_key(key)
        print(f"[INPUT] {user.display_name} → {name}")

        # Remove their reaction so they can press again
        try:
            await reaction.remove(user)
        except discord.Forbidden:
            pass  # Bot lacks Manage Messages permission


# ─────────────────────────────────────────────
# FRAME LOOP
# ─────────────────────────────────────────────
async def frame_loop():
    """Continuously post updated DOOM frames to Discord."""
    global game_message, last_frame_counter
    print("[DOOM] Frame loop started.")

    while is_running:
        await asyncio.sleep(FRAME_INTERVAL)

        if game_message is None or game_channel is None:
            break

        # Check process health
        if doom_process and doom_process.poll() is not None:
            await game_channel.send("💀 DOOM process died unexpectedly.")
            stop_doom()
            break

        result = read_frame_from_shm()
        if result is None:
            continue

        img, frame_counter = result

        # Skip if frame hasn't changed
        if frame_counter == last_frame_counter:
            continue
        last_frame_counter = frame_counter

        img = add_hud_overlay(img)
        png = image_to_bytes(img)

        try:
            # Edit the existing message with the new frame
            embed = discord.Embed(
                title="🔱 DOOM — Community Play",
                description=(
                    "**React below to control the game!**\n"
                    "⬆️ Forward · ⬇️ Back · ⬅️ Turn Left · ➡️ Turn Right\n"
                    "🔫 Fire · 🚪 Use · ↖️ Strafe L · ↗️ Strafe R · ✅ Enter · ❌ Esc"
                ),
                color=0xFF3300,
            )
            embed.set_image(url="attachment://doom.png")
            embed.set_footer(text=f"Frame #{frame_counter} | !killdoom to stop")

            # Discord doesn't allow editing attachments in-place, so we delete & repost
            await game_message.delete()
            game_message = await game_channel.send(
                embed=embed,
                file=discord.File(io.BytesIO(png), filename="doom.png"),
            )
            # Re-add reactions (they're lost on new message)
            for emoji in CONTROL_EMOJIS:
                try:
                    await game_message.add_reaction(emoji)
                except Exception:
                    pass

        except discord.HTTPException as e:
            print(f"[DISCORD] HTTP error posting frame: {e}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[LOOP] Unexpected error: {e}")

    print("[DOOM] Frame loop ended.")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
def handle_exit(sig, frame):
    stop_doom()
    sys.exit(0)

signal.signal(signal.SIGINT, handle_exit)
signal.signal(signal.SIGTERM, handle_exit)

if __name__ == "__main__":
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ Set your bot token! Either:")
        print("   export DISCORD_TOKEN=your_token_here")
        print("   or edit BOT_TOKEN in bot.py")
        sys.exit(1)
    client.run(BOT_TOKEN)
