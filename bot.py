import os
import re
import unicodedata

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
    for keyword, group in database.get_categories():
        if keyword in name.lower():
            return group
    if CHINESE.search(name) or any(word in name for word in FOOD_WORDS):
        return "Food"
    return "Other"


def row(label, amount):
    value = f"{amount:,.2f} ฿"
    width = sum(1 for c in label if unicodedata.category(c) != "Mn")
    return label + " " * max(1, 26 - width - len(value)) + value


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
    line = "─" * 26
    lines = [f"📊 SUMMARY ({period.upper()})", line, row("รายรับ", income), row("รายจ่าย", total)]
    lines += [row(f"  └ {group}", amount) for group, amount in spent.items()]
    lines += [line, row("คงเหลือ", income - total)]
    return "```\n" + "\n".join(lines) + "\n```"


class AddCategory(discord.ui.Modal, title="Add category"):
    category_name = discord.ui.TextInput(label="Category name", max_length=30)
    keywords = discord.ui.TextInput(label="Keywords (comma separated)", max_length=200)

    async def on_submit(self, interaction):
        name = self.category_name.value.strip()
        words = [w.strip().lower() for w in self.keywords.value.split(",") if w.strip()]
        if not name or not words:
            await interaction.response.send_message("Please enter a name and at least one keyword.")
            return
        database.add_category(name, words)
        await interaction.response.send_message(f"Added {name}: {', '.join(words)}")


class CategoryView(discord.ui.View):
    @discord.ui.button(label="Add category", style=discord.ButtonStyle.primary)
    async def add(self, interaction, button):
        await interaction.response.send_modal(AddCategory())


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

    if text == "!category" and room == "expenses":
        await message.channel.send("Add a new category:", view=CategoryView())
        return

    if text == "!del":
        row = database.delete_last(room)
        if row:
            await message.channel.send(f"Deleted🌀: {row[1]} {row[2]:,.2f} THB")
        else:
            await message.channel.send("👻 Nothing to delete!")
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
    await message.channel.send(f"complete✅ จด{label}: {name} {amount:,.2f} บาท")


client.run(os.getenv("DISCORD_TOKEN"))
