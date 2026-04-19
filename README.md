# 🔱 DOOM Discord Bot

Play the original DOOM in a Discord channel — community-controlled via emoji reactions!

```
⬆️ Forward   ⬇️ Back   ⬅️ Turn L   ➡️ Turn R
🔫 Fire      🚪 Use    ↖️ Strafe L  ↗️ Strafe R
✅ Enter     ❌ Escape
```

---

## How It Works

1. **doomgeneric** runs DOOM headlessly, writing each rendered frame to a shared memory file (`/tmp/doom_shm`)
2. The Python bot reads that file every 0.5s, converts the frame to a PNG, and posts it to Discord
3. Players react with emojis → the bot sends keystrokes to DOOM's stdin → DOOM responds

---

## Project Structure

```
doom-discord-bot/
├── bot.py                # Discord bot (main file)
├── doomgeneric_shm.c     # Headless DOOM renderer patch
├── .env.example          # Environment variable template
├── .gitignore            # Keeps secrets and binaries out of git
├── requirements.txt      # Python dependencies
└── README.md             # This file

# Files you add yourself (not committed to git):
├── .env                  # Your secret bot token
├── doom1.wad             # DOOM shareware WAD
└── doomgeneric/          # Cloned + compiled separately
    └── doomgeneric       # Compiled binary
```

---

## Step-by-Step Setup

### Step 1 — System dependencies

Run these on your Linux machine (Ubuntu/Debian):

```bash
sudo apt-get update
sudo apt-get install -y git build-essential python3-pip wget
```

---

### Step 2 — Python dependencies

```bash
pip3 install -r requirements.txt
```

This installs `discord.py`, `Pillow`, and `python-dotenv`.

---

### Step 3 — Get a WAD file

You need a DOOM WAD file (the game data). The shareware episode is free and legal:

```bash
wget https://distro.ibiblio.org/slitaz/sources/packages/d/doom1.wad
```

Place `doom1.wad` in the project root. If you own the full game, you can use `doom.wad` instead — just update `WAD_PATH` in your `.env`.

---

### Step 4 — Build doomgeneric with the SHM patch

doomgeneric is an open-source port of DOOM designed for custom renderers. We replace its display backend with our headless shared-memory renderer.

```bash
# 1. Clone doomgeneric
git clone https://github.com/ozkl/doomgeneric.git

# 2. Copy our custom renderer into it
cp doomgeneric_shm.c doomgeneric/

# 3. Edit doomgeneric/Makefile:
#    - Replace "doomgeneric_sdl.c" with "doomgeneric_shm.c"
#    - Add "-lpthread" to LDFLAGS
cd doomgeneric
sed -i 's/doomgeneric_sdl\.c/doomgeneric_shm.c/g' Makefile
sed -i '/^LDFLAGS/s/$/ -lpthread/' Makefile

# 4. Build
make

# 5. Verify the binary exists
ls -lh doomgeneric
cd ..
```

> **If the `sed` commands don't work**, open `Makefile` manually in a text editor:
> - Find the line containing `doomgeneric_sdl.c` and replace it with `doomgeneric_shm.c`
> - Find the `LDFLAGS` line and add `-lpthread` to it

---

### Step 5 — Create your Discord bot

1. Go to [discord.com/developers/applications](https://discord.com/developers/applications)
2. Click **New Application**, give it a name (e.g. "DOOM Bot")
3. Go to the **Bot** tab → click **Add Bot**
4. Under **Token**, click **Reset Token** and copy it — you'll need this in Step 6
5. Scroll down and enable these **Privileged Gateway Intents**:
   - ✅ Message Content Intent
6. Go to **OAuth2 → URL Generator**:
   - Under **Scopes**, check `bot`
   - Under **Bot Permissions**, check:
     - `Send Messages`
     - `Manage Messages` *(needed to remove reactions)*
     - `Add Reactions`
     - `Read Message History`
     - `Attach Files`
     - `Embed Links`
7. Copy the generated URL at the bottom and open it in your browser to invite the bot to your server

---

### Step 6 — Configure environment variables

Copy the example env file and fill in your token:

```bash
cp .env.example .env
```

Edit `.env`:

```env
DISCORD_TOKEN=your_bot_token_here
DOOM_BINARY=./doomgeneric/doomgeneric
WAD_PATH=./doom1.wad
```

> ⚠️ Never share or commit your `.env` file. It's already in `.gitignore`.

---

### Step 7 — Run the bot

```bash
python3 bot.py
```

You should see:
```
[BOT] Logged in as DOOM Bot#1234
[BOT] Use !doom in a channel to start playing!
```

---

### Step 8 — Play!

In any Discord channel the bot has access to, type:

```
!doom
```

The bot will start DOOM, post the first frame as an image, and add reaction controls. Anyone in the channel can react to control the game!

---

## Discord Commands

| Command | Description |
|---|---|
| `!doom` | Start DOOM in this channel |
| `!killdoom` | Stop the running game |
| `!doomhelp` | Show commands and controls |

## Controls

| Emoji | Action |
|---|---|
| ⬆️ | Move Forward |
| ⬇️ | Move Backward |
| ⬅️ | Turn Left |
| ➡️ | Turn Right |
| 🔫 | Fire |
| 🚪 | Use / Open door |
| ↖️ | Strafe Left |
| ↗️ | Strafe Right |
| ✅ | Enter / Select |
| ❌ | Escape / Menu |

---

## Troubleshooting

### "doomgeneric binary not found"
Make sure you completed Step 4 and the binary is at `./doomgeneric/doomgeneric`. Check with `ls doomgeneric/doomgeneric`.

### "WAD file not found"
Make sure `doom1.wad` is in the project root and `WAD_PATH` in `.env` matches its location.

### "Couldn't read a frame from DOOM"
The binary isn't writing frames. Verify the patch was applied correctly:
```bash
# Test manually — after a few seconds /tmp/doom_shm should appear
DOOM_SHM_PATH=/tmp/doom_shm ./doomgeneric/doomgeneric -iwad doom1.wad -nomusic -nosound &
sleep 5
ls -lh /tmp/doom_shm
```

### Bot posts frames but they look frozen
DOOM may have crashed. Run `!killdoom` and `!doom` again. Check terminal output for errors.

### Reactions aren't being removed
The bot needs the **Manage Messages** permission. Re-invite it using Step 5 with that permission enabled. The game still works without it — reactions just accumulate.

### "Missing Message Content Intent"
In the Discord Developer Portal, go to your bot → **Bot** tab → enable **Message Content Intent**.

---

## Notes

- Only one game session can run at a time (one channel at a time)
- Sound is disabled (`-nomusic -nosound`) since the bot runs headlessly
- The shareware `doom1.wad` includes Episode 1 (9 levels). Use the full `doom.wad` for all 3 episodes
- Tested on Ubuntu 22.04 / 24.04 with Python 3.10+

---

## License

- **Bot code**: MIT
- **doomgeneric**: MIT — [github.com/ozkl/doomgeneric](https://github.com/ozkl/doomgeneric)
- **DOOM engine**: GPL-2.0
- **doom1.wad**: Freely distributable shareware. The full `doom.wad` requires a legitimate purchase.
