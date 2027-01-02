import os
import re
import unicodedata
from datetime import datetime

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
    if CHINESE.search(name):
        return "Food"
    for keyword, group in database.get_categories():
        if keyword in name.lower():
            return group
    if any(word in name for word in FOOD_WORDS):
        return "Food"
    return "Other"


def row(label, amount):
    value = f"{amount:,.2f} ฿"
    width = sum(1 for c in label if unicodedata.category(c) != "Mn")
    return label + " " * max(1, 26 - width - len(value)) + value


def category_emoji(title):
    default = "🍔" if title == "Food" else "📦"
    return database.get_emojis().get(title, default)


def category_list():
    groups = {"Food": list(FOOD_WORDS)}
    for keyword, name in database.get_categories():
        groups.setdefault(name, []).append(keyword)

    lines = ["🗂️ CATEGORIES", "━" * 14]
    for name, words in groups.items():
        if name != "Other":
            lines += [f"{category_emoji(name)} {name}", f"     {', '.join(words)}"]
    other = groups.get("Other", []) + ["รายการที่ไม่ตรง keyword ไหนเลย"]
    lines += [f"{category_emoji('Other')} Other", f"     {', '.join(other)}"]
    return "\n".join(lines)[:1900]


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


DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]
MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]


def history_pages(kind, size=10):
    records = [(record_id, name, amount, datetime.fromisoformat(date)) for record_id, name, amount, date in database.history(kind)]
    totals = {}
    for _, _, amount, when in records:
        totals[when.date()] = totals.get(when.date(), 0) + amount

    label = "รายรับ" if kind == "income" else "รายจ่าย"
    sign = "+" if kind == "income" else "-"
    pages = []
    for i in range(0, len(records), size):
        lines = []
        month = day = None
        chunk = records[i:i + size]
        for index, (number, name, amount, when) in enumerate(chunk):
            if (when.year, when.month) != month:
                month = (when.year, when.month)
                lines.append(f"🗓️ {MONTHS[when.month - 1]} {when.year}\n" + "━" * 14)
            elif when.date() != day:
                lines.append("")
            if when.date() != day:
                day = when.date()
                lines.append(f"📍 {DAYS[when.weekday()]} {when.day} {MONTHS[when.month - 1]} · {label} {sign}฿{totals[day]:,.2f}")
            last = index == len(chunk) - 1 or chunk[index + 1][3].date() != day
            branch, stem = ("└", " ") if last else ("├", "│")
            group = ""
            if kind == "expenses":
                title = category(name)
                group = f" · {category_emoji(title)} {title}"
            lines.append(f"{branch} #{number} {name[:80]}  {sign}฿{amount:,.2f}")
            lines.append(f"{stem}    {when:%H:%M}{group}")
        pages.append("\n".join(lines))
    return pages


class HistoryView(discord.ui.View):
    def __init__(self, pages):
        super().__init__(timeout=300)
        self.pages = pages
        self.page = 0
        self.update_buttons()

    def content(self):
        return f"{self.pages[self.page]}\n\n-# Page {self.page + 1}/{len(self.pages)}"

    def update_buttons(self):
        self.newer.disabled = self.page == 0
        self.older.disabled = self.page == len(self.pages) - 1

    async def turn(self, interaction, step):
        self.page += step
        self.update_buttons()
        await interaction.response.edit_message(content=self.content(), view=self)

    @discord.ui.button(label="◀ Newer")
    async def newer(self, interaction, button):
        await self.turn(interaction, -1)

    @discord.ui.button(label="Older ▶")
    async def older(self, interaction, button):
        await self.turn(interaction, 1)


class AddCategory(discord.ui.Modal, title="Add category"):
    category_name = discord.ui.TextInput(label="Category name", max_length=30)
    keywords = discord.ui.TextInput(label="Keywords (comma separated)", max_length=200)
    emoji = discord.ui.TextInput(label="Emoji (optional)", required=False, max_length=60)

    async def on_submit(self, interaction):
        name = self.category_name.value.strip()
        words = [w.strip().lower() for w in self.keywords.value.split(",") if w.strip()]
        if not name or not words:
            await interaction.response.send_message("Please enter a name and at least one keyword.")
            return
        database.add_category(name, words, self.emoji.value.strip())
        name = dict(database.get_categories())[words[0]]
        icon = category_emoji(name)
        await interaction.response.send_message(f"Added {icon} {name}: {', '.join(words)}")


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
    parts = text.split()
    if len(parts) > 1 and parts[0] == "!del" and room in ("summary", "income", "expenses"):
        kinds = {"ex": "expenses", "in": "income"}
        kind = kinds.get(parts[1]) if room == "summary" else room
        number = parts[-1].lstrip("#")
        length = 3 if room == "summary" else 2
        if len(parts) != length or not kind or not number.isdecimal() or not 0 < int(number) < 10**12:
            example = "!del ex 2 or !del in 2" if room == "summary" else "!del 2"
            await message.channel.send(f"Use: {example}")
            return
        row = database.delete_by_number(kind, int(number))
        if row:
            await message.channel.send(f"Deleted {kind} #{int(number)}: {row[1]} {row[2]:,.2f} THB")
        else:
            await message.channel.send(f"No {kind} record #{int(number)}.")
        return

    if room == "summary":
        if text == "!listcat":
            await message.channel.send(category_list())
            return

        if text == "!delcategory" or text.startswith("!delcategory "):
            name = text[len("!delcategory"):].strip()
            if not name:
                await message.channel.send("Use: !delcategory Travel")
            elif name.lower() in ("food", "other"):
                await message.channel.send("Food and Other cannot be deleted.")
            else:
                deleted = database.delete_category(name)
                if deleted:
                    await message.channel.send(f"Deleted category: {', '.join(deleted)}")
                else:
                    await message.channel.send(f"No category named {name[:80]}.")
            return

        if text in PERIODS:
            await message.channel.send(summary(PERIODS[text]))
        elif text in ("!listex", "!listin"):
            pages = history_pages("expenses" if text == "!listex" else "income")
            if pages:
                view = HistoryView(pages)
                await message.channel.send(view.content(), view=view)
            else:
                await message.channel.send("No records in the last 3 months.")
        return

    if room not in ("income", "expenses"):
        return

    if text == "!category" and room == "expenses":
        await message.channel.send(category_list() + "\n\nAdd a new category:", view=CategoryView())
        return

    if text == "!del":
        row = database.delete_last(room)
        if row:
            await message.channel.send(f"Deleted🌀: {row[1]} {row[2]:,.2f} THB")
        else:
            await message.channel.send("👻 Nothing to delete!")
        return

    editing = text == "!edit" or text.startswith("!edit ")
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
    tag = ""
    if room == "expenses":
        title = category(name)
        tag = f" · {category_emoji(title)} {title}"
    await message.channel.send(f"complete✅ จด{label}: {name} {amount:,.2f} บาท{tag}")


client.run(os.getenv("DISCORD_TOKEN"))
