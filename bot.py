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
FOOD_WORDS = ["ข้าว", "อาหาร", "มื้อ", "ขนม", "ของกิน"]
CHINESE = re.compile(r"[\u4e00-\u9fff]")
PERIODS = {"!day": "day", "!week": "week", "!month": "month", "!year": "year"}


def category(name):
    if CHINESE.search(name) or any(word in name for word in FOOD_WORDS):
        return "Food"
    return "Other"


def summary(period):
    income = 0
    spent = {}
    for kind, name, amount in database.fetch(period):
        if kind == "income":
            income += amount
        else:
            group = category(name)
            spent[group] = spent.get(group, 0) + amount

    total = sum(spent.values())
    lines = [f"📊 Summary ({period})", f"รายรับ: {income:,.2f} บาท", f"รายจ่าย: {total:,.2f} บาท"]
    lines += [f"• {group}: {amount:,.2f} บาท" for group, amount in spent.items()]
    lines.append(f"คงเหลือ: {income - total:,.2f} บาท")
    return "\n".join(lines)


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
    if room == "summary":
        if text in PERIODS:
            await message.channel.send(summary(PERIODS[text]))
        return

    if room not in ("income", "expenses"):
        return

    if text == "!del":
        row = database.delete_last(room)
        if row:
            await message.channel.send(f"Deleted: {row[1]} {row[2]:,.2f} THB")
        else:
            await message.channel.send("Nothing to delete.")
        return

    editing = text.startswith("!edit")
    if editing:
        text = text[len("!edit"):].strip()

    match = PATTERN.match(text)
    if editing and not match:
        await message.channel.send("พิมพ์แบบนี้: !edit ข้าวมันไก่ 50")
        return
    if text.startswith("!") or not match:
        return

    name = match.group(1).strip()
    amount = float(match.group(2).replace(",", "") + (match.group(3) or ""))

    if room == "expenses" and any(word in name for word in INCOME_WORDS):
        await message.channel.send("!This looks like income. Please enter it in #income.")
        return

    if editing:
        row = database.edit_last(room, name, amount)
        if row:
            await message.channel.send(f"แก้แล้ว: {row[1]} {row[2]:,.2f} → {name} {amount:,.2f} บาท")
        else:
            await message.channel.send("ไม่มีรายการให้แก้")
        return

    database.save(room, name, amount)
    label = "รายรับ" if room == "income" else "รายจ่าย"
    await message.channel.send(f"complete! จด{label}: {name} {amount:,.2f} บาท")


client.run(os.getenv("DISCORD_TOKEN"))
