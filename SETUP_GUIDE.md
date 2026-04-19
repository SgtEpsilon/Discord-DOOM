# 🔱 DOOM Discord Bot — Setup Guide

> **No experience needed.** Follow each step exactly, copy-paste the commands, and you'll be playing DOOM in Discord in about 15 minutes.

---

## Which guide do you need?

- 🪟 **Windows** — [Jump to Windows setup](#windows-setup)
- 🐧 **Linux** — [Jump to Linux setup](#linux-setup)

---

## Windows Setup

Windows can't run this bot directly, but **WSL2** (Windows Subsystem for Linux) gives you a full Linux environment inside Windows. It takes about 5 minutes to set up and you only do it once.

### Part 1 — Install WSL2

**Step 1.** Click the Start menu, search for **PowerShell**, right-click it, and choose **"Run as administrator"**.

**Step 2.** Paste this and press Enter:

```powershell
wsl --install
```

This installs WSL2 with Ubuntu automatically. It will take a few minutes.

**Step 3.** When it finishes, **restart your PC**.

**Step 4.** After restarting, Ubuntu will open automatically and ask you to create a username and password. Pick anything you like — you'll need this password when commands ask for `sudo`.

> ⚠️ When typing your password, nothing appears on screen — that's normal. Just type it and press Enter.

**Step 5.** You now have a Linux terminal. Keep it open and continue from **Part 2** below.

> 💡 In the future, open Ubuntu by searching "Ubuntu" in the Start menu.

---

### Part 2 — Get the bot files

**Step 6.** In your Ubuntu terminal, install the required tools:

```bash
sudo apt-get update && sudo apt-get install -y git build-essential python3-pip wget
```

Type your password if asked. This takes 1–3 minutes.

**Step 7.** Clone the bot repo (replace with your actual GitHub URL):

```bash
git clone https://github.com/YOUR_USERNAME/doom-discord-bot.git
cd doom-discord-bot
```

> 💡 If you haven't pushed to GitHub yet, copy the files into Ubuntu's home folder instead. Your Windows `C:\` drive is accessible at `/mnt/c/` inside WSL. For example:
> ```bash
> cp -r /mnt/c/Users/YourName/doom-discord-bot ~/doom-discord-bot
> cd ~/doom-discord-bot
> ```

**Step 8.** Install Python packages:

```bash
pip3 install -r requirements.txt
```

---

### Part 3 — Get the DOOM WAD file

The WAD file contains all the game data (levels, graphics, sounds). The shareware episode is free and legal.

**Step 9.** Download it (run this inside the `doom-discord-bot` folder):

```bash
wget https://distro.ibiblio.org/slitaz/sources/packages/d/doom1.wad
```

**Step 10.** Check it downloaded correctly:

```bash
ls -lh doom1.wad
```

You should see a file around **4.2 MB**. If you see an error, try the wget command again.

> 💡 If you own the full game on Steam or GOG, you can use your `doom.wad` instead. Find it in your DOOM install folder, copy it to the bot folder, and set `WAD_PATH=./doom.wad` in your `.env` file later.

---

### Part 4 — Build doomgeneric

doomgeneric is an open-source DOOM port. We patch it to run without a screen and write frames to a file the bot can read.

**Step 11.** Run all of this (paste it all at once and press Enter):

```bash
git clone https://github.com/ozkl/doomgeneric.git
cp doomgeneric_shm.c doomgeneric/
cd doomgeneric
sed -i 's/doomgeneric_sdl\.c/doomgeneric_shm.c/g' Makefile
sed -i '/^LDFLAGS/s/$/ -lpthread/' Makefile
make
cd ..
```

This will print a lot of text — that's normal. Wait for it to finish.

**Step 12.** Check the binary was created:

```bash
ls -lh doomgeneric/doomgeneric
```

You should see a file around **1–3 MB**. If you get "No such file", the build failed — check that Step 6 completed without errors.

> ⚠️ If you see errors about SDL not found, that's fine — we replaced SDL. Any other compile errors mean something went wrong in Step 6. Run `sudo apt-get install -y build-essential` and try Step 11 again.

---

### Part 5 — Create your Discord bot

**Step 13.** Go to [discord.com/developers/applications](https://discord.com/developers/applications) in your browser.

**Step 14.** Click **New Application** (top right) → give it a name like `DOOM Bot` → click **Create**.

**Step 15.** In the left sidebar, click **Bot** → click **Add Bot** → confirm.

**Step 16.** Click **Reset Token** → click **Copy**. Paste this token somewhere safe (like Notepad). You'll need it in Step 19.

> ⚠️ Treat this token like a password. Never share it or commit it to GitHub.

**Step 17.** Scroll down on the same Bot page. Under **Privileged Gateway Intents**, turn on **Message Content Intent**.

**Step 18.** In the left sidebar, click **OAuth2** → **URL Generator**.
- Under **Scopes**, tick `bot`
- Under **Bot Permissions**, tick all of these:
  - `Send Messages`
  - `Manage Messages`
  - `Add Reactions`
  - `Read Message History`
  - `Attach Files`
  - `Embed Links`

Scroll to the bottom, copy the **Generated URL**, paste it into your browser, and invite the bot to your server.

---

### Part 6 — Set up your secret token

**Step 19.** Back in your Ubuntu terminal (still in the `doom-discord-bot` folder), run:

```bash
cp .env.example .env
nano .env
```

This opens a text editor. Use the arrow keys to move to the `your_bot_token_here` part and replace it with the token you copied in Step 16. The file should look like this:

```
DISCORD_TOKEN=paste_your_token_here
DOOM_BINARY=./doomgeneric/doomgeneric
WAD_PATH=./doom1.wad
```

**Step 20.** Save and close:
- Press `Ctrl + O` then `Enter` to save
- Press `Ctrl + X` to exit

---

### Part 7 — Run the bot

**Step 21.** Start the bot:

```bash
python3 bot.py
```

You should see:

```
[BOT] Logged in as DOOM Bot#1234
[BOT] Use !doom in a channel to start playing!
```

If you see an error about the token, double-check your `.env` file.

**Step 22.** Go to Discord, open any channel your bot is in, and type:

```
!doom
```

The bot will start DOOM, post a screenshot, and add emoji reactions. Click the reactions to play!

> 💡 To stop the bot, press `Ctrl + C` in the terminal. Type `!killdoom` in Discord to stop a running game without stopping the bot.

---

---

## Linux Setup

### Part 1 — Install dependencies

**Step 1.** Open a terminal (`Ctrl + Alt + T` on Ubuntu) and run:

```bash
sudo apt-get update && sudo apt-get install -y git build-essential python3-pip wget
```

Type your password if asked. This takes 1–3 minutes.

---

### Part 2 — Get the bot files

**Step 2.** Clone the repo (replace with your actual GitHub URL):

```bash
git clone https://github.com/YOUR_USERNAME/doom-discord-bot.git
cd doom-discord-bot
```

**Step 3.** Install Python packages:

```bash
pip3 install -r requirements.txt
```

---

### Part 3 — Get the DOOM WAD file

**Step 4.** Download the free shareware WAD (run this inside the `doom-discord-bot` folder):

```bash
wget https://distro.ibiblio.org/slitaz/sources/packages/d/doom1.wad
```

**Step 5.** Confirm it downloaded:

```bash
ls -lh doom1.wad
```

You should see a file around **4.2 MB**.

> 💡 Own the full game? Copy your `doom.wad` here instead, and set `WAD_PATH=./doom.wad` in your `.env` file later.

---

### Part 4 — Build doomgeneric

**Step 6.** Run all of this at once:

```bash
git clone https://github.com/ozkl/doomgeneric.git
cp doomgeneric_shm.c doomgeneric/
cd doomgeneric
sed -i 's/doomgeneric_sdl\.c/doomgeneric_shm.c/g' Makefile
sed -i '/^LDFLAGS/s/$/ -lpthread/' Makefile
make
cd ..
```

**Step 7.** Confirm the binary built correctly:

```bash
ls -lh doomgeneric/doomgeneric
```

You should see a file around **1–3 MB** with no extension.

> ⚠️ Compile errors? Make sure Step 1 completed without errors, then try again. Errors about SDL are fine and expected — we replaced SDL with our own renderer.

---

### Part 5 — Create your Discord bot

**Step 8.** Go to [discord.com/developers/applications](https://discord.com/developers/applications) in your browser.

**Step 9.** Click **New Application** (top right) → give it a name like `DOOM Bot` → click **Create**.

**Step 10.** In the left sidebar, click **Bot** → click **Add Bot** → confirm.

**Step 11.** Click **Reset Token** → **Copy**. Save it somewhere — you'll need it in Step 14.

> ⚠️ Treat this token like a password. Never share it or commit it to GitHub.

**Step 12.** Still on the Bot page, scroll down. Under **Privileged Gateway Intents**, turn on **Message Content Intent**.

**Step 13.** In the left sidebar, click **OAuth2** → **URL Generator**.
- Under **Scopes**, tick `bot`
- Under **Bot Permissions**, tick:
  - `Send Messages`
  - `Manage Messages`
  - `Add Reactions`
  - `Read Message History`
  - `Attach Files`
  - `Embed Links`

Scroll to the bottom, copy the **Generated URL**, open it in your browser, and invite the bot to your server.

---

### Part 6 — Set up your secret token

**Step 14.** Back in your terminal (inside the `doom-discord-bot` folder):

```bash
cp .env.example .env
nano .env
```

Replace `your_bot_token_here` with the token you copied in Step 11:

```
DISCORD_TOKEN=paste_your_token_here
DOOM_BINARY=./doomgeneric/doomgeneric
WAD_PATH=./doom1.wad
```

Save with `Ctrl + O` then `Enter`. Exit with `Ctrl + X`.

---

### Part 7 — Run the bot

**Step 15.** Start the bot:

```bash
python3 bot.py
```

You should see:

```
[BOT] Logged in as DOOM Bot#1234
[BOT] Use !doom in a channel to start playing!
```

**Step 16.** In Discord, go to any channel your bot is in and type:

```
!doom
```

The bot will post a DOOM frame and add emoji reactions. Click them to play!

> 💡 `Ctrl + C` in the terminal stops the bot. `!killdoom` in Discord stops the game.

---

## Discord Commands

| Command | What it does |
|---|---|
| `!doom` | Start DOOM in this channel |
| `!killdoom` | Stop the running game |
| `!doomhelp` | Show all commands and controls |

## Controls

React to the game message with these emojis:

| Emoji | Action |
|---|---|
| ⬆️ | Move forward |
| ⬇️ | Move backward |
| ⬅️ | Turn left |
| ➡️ | Turn right |
| 🔫 | Fire |
| 🚪 | Use / open door |
| ↖️ | Strafe left |
| ↗️ | Strafe right |
| ✅ | Enter / select |
| ❌ | Escape / menu |

---

## Troubleshooting

**"doomgeneric binary not found"**
Run `ls doomgeneric/doomgeneric` — if it's not there, the build failed. Repeat Part 4.

**"WAD file not found"**
Run `ls doom1.wad` — if it's not there, repeat Part 3.

**"Couldn't read a frame from DOOM"**
The renderer patch didn't apply correctly. Check that `doomgeneric_shm.c` was copied into the `doomgeneric/` folder before building, then rebuild.

**"Invalid token" or bot doesn't come online**
Open `.env` and make sure there are no spaces around the `=` sign and no extra characters around your token.

**Reactions aren't being removed**
The bot needs the **Manage Messages** permission. Re-invite it using the OAuth2 URL Generator with that permission ticked. The game still works without it — reactions just pile up.

**"Missing Message Content Intent"**
Go to the Discord Developer Portal → your app → Bot → turn on **Message Content Intent**.

**On WSL: the bot works but seems slow**
This is normal for WSL — file I/O across the Windows/Linux boundary adds latency. Keep your project files inside WSL's filesystem (e.g. `~/doom-discord-bot`) rather than under `/mnt/c/` for best performance.
