"""Telegram front-end for A001. Runs the real CLI, so answers match the agent exactly.

Run from the agent folder:  python -m interfaces.telegram_bot
Env: A001_BOT_TOKEN (required), A001_BOT_ALLOWED_IDS (comma-separated Telegram user ids; empty = anyone).
A001 is read-only, and so is this bot: only the commands in READONLY can run.
"""
import asyncio
import os
import re
import sys
from pathlib import Path

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

AGENT_DIR = Path(__file__).resolve().parent.parent
READONLY = {"detectors", "skills", "chains", "providers", "doctor", "metrics"}
ADDR = re.compile(r"^(0x[0-9a-fA-F]{40}|[1-9A-HJ-NP-Za-km-z]{25,60})$")
ALLOWED = {int(i) for i in os.environ.get("A001_BOT_ALLOWED_IDS", "").split(",") if i.strip()}


async def a001(*args: str) -> str:
    p = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "cli", *args, cwd=AGENT_DIR,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        out, _ = await asyncio.wait_for(p.communicate(), timeout=110)
    except asyncio.TimeoutError:
        p.kill()
        return "Timeout: agent ne 110s mein jawab nahi diya."
    return out.decode(errors="replace").strip() or "(empty output)"


async def reply(update: Update, text: str) -> None:
    for i in range(0, len(text), 3900):  # Telegram limit is 4096
        await update.message.reply_text(text[i:i + 3900])


def allowed(update: Update) -> bool:
    return not ALLOWED or update.effective_user.id in ALLOWED


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if allowed(update):
        await reply(update, "A001 Blockchain Intelligence Agent.\nAddress bhejo ya /investigate <address> [chain]\n"
                    "Commands: /" + " /".join(sorted(READONLY)))


async def simple(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if allowed(update):
        await reply(update, await a001(update.message.text.split()[0].lstrip("/").split("@")[0]))


async def investigate(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    a = ctx.args
    if not a or not ADDR.match(a[0]):
        return await reply(update, "Use: /investigate <address> [chain]")
    await update.message.reply_text("Investigating...")
    await reply(update, await a001("investigate", "--address", a[0], *(["--chain", a[1]] if len(a) > 1 and a[1].isalnum() else [])))


async def bare_address(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.args = update.message.text.split()[:1]
    await investigate(update, ctx)


def main() -> None:
    app = ApplicationBuilder().token(os.environ["A001_BOT_TOKEN"]).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("investigate", investigate))
    app.add_handler(CommandHandler(sorted(READONLY), simple))
    app.add_handler(MessageHandler(filters.Regex(ADDR.pattern), bare_address))
    app.run_polling()


if __name__ == "__main__":
    main()
