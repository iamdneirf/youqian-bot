import os
import re

import discord
from dotenv import load_dotenv

import database

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

PATTERN = re.compile(r"^(.+?)\s*(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d{1,2})?$")
INCOME_WORDS = ["เงินเดือน", "ค่าจ้าง"]


@client.event
async def on_ready():
    print(f"{client.user} is online!")


@client.event
async def on_message(message):
    if message.author.bot:
        return

    text = message.content.strip()
    if text == "!ping":
        await message.channel.send("pong")
        return

    room = getattr(message.channel, "name", "")
    if room not in ("income", "expenses"):
        return

    match = PATTERN.match(text)
    if text.startswith("!") or not match:
        return

    name = match.group(1).strip()
    amount = float(match.group(2).replace(",", "") + (match.group(3) or ""))

    if room == "expenses" and any(word in name for word in INCOME_WORDS):
        await message.channel.send("!This looks like income. Please enter it in #income.")
        return

    database.save(room, name, amount)
    label = "รายรับ" if room == "income" else "รายจ่าย"
    await message.channel.send(f"complete! จด{label}: {name} {amount:,.2f} บาท")


client.run(os.getenv("DISCORD_TOKEN"))
