import logging
import os
import re
import asyncio
import html
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.exceptions import TelegramBadRequest
import aiohttp
from logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

if not BOT_TOKEN:
    logger.critical("BOT_TOKEN not found in environment variables.")
    exit(1)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

TAG_RE = re.compile(r"<[^>]+>")
BATCH_SIZE = 3


class Form(StatesGroup):
    waiting_for_type = State()
    waiting_for_genres = State()
    waiting_for_tags = State()
    viewing_results = State()


# ================== GENRES ==================
ALL_GENRES = [
    "Action", "Adventure", "Comedy", "Drama", "Fantasy", "Horror",
    "Mahou Shoujo", "Mecha", "Music", "Mystery", "Psychological", "Romance",
    "Sci-Fi", "Slice of Life", "Sports", "Supernatural", "Thriller", "Isekai",
]

GENRE_PRIORITY = [
    "Action", "Adventure", "Comedy", "Drama", "Fantasy", "Horror", "Isekai",
    "Mystery", "Psychological", "Romance", "Sci-Fi", "Slice of Life", "Sports",
    "Supernatural", "Thriller", "Mahou Shoujo", "Mecha", "Music",
]


def get_ordered_genres() -> list[str]:
    priority = [g for g in GENRE_PRIORITY if g in ALL_GENRES]
    rest = sorted(g for g in ALL_GENRES if g not in GENRE_PRIORITY)
    return priority + rest


ORDERED_GENRES = get_ordered_genres()
GENRE_PAGE_SIZE = 18


def get_genre_keyboard(page: int = 0, selected: list[str] | None = None) -> InlineKeyboardMarkup:
    selected = selected or []
    rows: list[list[InlineKeyboardButton]] = []
    total_pages = max(1, (len(ORDERED_GENRES) + GENRE_PAGE_SIZE - 1) // GENRE_PAGE_SIZE)

    start = page * GENRE_PAGE_SIZE
    end = start + GENRE_PAGE_SIZE
    page_genres = ORDERED_GENRES[start:end]

    for i in range(0, len(page_genres), 2):
        row = []
        g1 = page_genres[i]
        mark1 = "✅ " if g1 in selected else ""
        row.append(InlineKeyboardButton(text=f"{mark1}{g1}", callback_data=f"genre_{g1}"))
        if i + 1 < len(page_genres):
            g2 = page_genres[i + 1]
            mark2 = "✅ " if g2 in selected else ""
            row.append(InlineKeyboardButton(text=f"{mark2}{g2}", callback_data=f"genre_{g2}"))
        rows.append(row)

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Prev", callback_data=f"gpage_prev_{page}"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton(text="➡️ More", callback_data=f"gpage_next_{page}"))
    if nav_row:
        rows.append(nav_row)

    action_row = [InlineKeyboardButton(text="⬅️ Format", callback_data="back_to_type")]
    if selected:
        action_row.append(InlineKeyboardButton(text="🧹 Clear", callback_data="clear_genres"))
    action_row.append(InlineKeyboardButton(text="➡️ Next: Tags", callback_data="to_tags"))
    rows.append(action_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


# ================== TAGS ==================
POPULAR_TAGS = [
    "4-koma", "Achromatic", "Achronological Order", "Acrobatics", "Acting", "Adoption", "Advertisement",
    "Afterlife", "Age Gap", "Age Regression", "Agriculture", "Airsoft", "Alchemy", "Aliens",
    "Alternate Universe", "American Football", "Amnesia", "Anachronism", "Ancient China", "Angels",
    "Animals", "Anthology", "Anthropomorphism", "Anti-Hero", "Archery", "Aromantic", "Arranged Marriage",
    "Artificial Intelligence", "Assassins", "Astronomy", "Athletics", "Augmented Reality",
    "Autobiographical", "Aviation", "Badminton", "Ballet", "Band", "Bar", "Baseball", "Basketball",
    "Battle Royale", "Biographical", "Blackmail", "Board Game", "Boarding School",
    "Body Horror", "Body Image", "Body Swapping", "Bowling", "Boxing", "Brainwashing",
    "Bullying", "Butler", "Calligraphy", "Camping", "Card Battle", "Cars", "Centaur",
    "CGI", "Cheating", "Cheerleading", "Chibi", "Chimera", "Chuunibyou", "Circus", "Class Struggle",
    "Classic Literature", "Classical Music", "Clone", "Coastal", "College", "Coming of Age",
    "Conspiracy", "Cosmic Horror", "Cosplay", "Cowboys", "Crafts", "Creature Taming", "Crime",
    "Criminal Organization", "Crossover", "Cult", "Cultivation", "Curses", "Cyberpunk", "Cyborg", "Cycling",
    "Dancing", "Death Game", "Delinquents", "Demons", "Denpa", "Desert", "Detective", "Dinosaurs",
    "Disability", "Dissociative Identities", "Dragons", "Drawing", "Drugs", "Dungeon",
    "Dystopian", "E-Sports", "Eco-Horror", "Economics", "Educational", "Elderly Protagonist", "Elf",
    "Ensemble Cast", "Environmental", "Episodic", "Espionage", "Estranged Family", "Exiled",
    "Exorcism", "Fairy", "Fairy Tale", "Fake Relationship", "Family Life", "Fashion", "Female Harem",
    "Female Protagonist", "Fencing", "Filmmaking", "Firefighters", "Fishing", "Fitness", "Flash",
    "Food", "Football", "Foreign", "Found Family", "Fugitive", "Full CGI", "Full Color", "Gambling", "Gangs",
    "Ghost", "Go", "Goblin", "Gods", "Golf", "Gore", "Graduation Project", "Guns",
    "Handball", "Hikikomori", "Hip-hop Music", "Historical", "Homeless",
    "Horticulture", "Human Experimentation", "Ice Sports", "Idol", "Indigenous Cultures", "Inn",
    "Interspecies", "Isekai", "Jazz Music", "Josei", "Kids", "Kingdom Management", "Language Barrier",
    "Lost Civilization", "Love Triangle", "Mafia", "Magic", "Mahjong", "Maids",
    "Makeup", "Male Protagonist", "Manzai", "Marriage", "Martial Arts", "Matchmaking", "Matriarchy",
    "Medicine", "Medieval", "Memory Manipulation", "Mermaid", "Meta", "Metal Music", "Middle East", "Military",
    "Mixed Media", "Modeling", "Monster Boy", "Monster Girl", "Mopeds", "Motorcycles",
    "Mountaineering", "Musical Theater", "Mythology", "Natural Disaster", "Necromancy", "Ninja",
    "No Dialogue", "Noir", "Non-fiction", "Nun", "Office", "Office Lady", "Ojou-sama",
    "Orphan", "Otaku Culture", "Outdoor Activities", "Pandemic", "Parenthood", "Parkour", "Parody", "Philosophy",
    "Photography", "Pirates", "Poker", "Police", "Politics", "Post-Apocalyptic", "POV", "Poverty",
    "Pregnancy", "Primarily Adult Cast", "Primarily Animal Cast", "Primarily Child Cast", "Primarily Female Cast",
    "Primarily Male Cast", "Primarily Teen Cast", "Prison", "Prophecy", "Proxy Battle", "Puppetry",
    "Real Robot", "Rehabilitation", "Reincarnation", "Religion", "Rescue", "Restaurant", "Revenge", "Reverse Isekai",
    "Robots", "Rock Music", "Royal Affairs", "Rugby", "Rural", "Samurai", "Satire", "School", "School Club",
    "Scuba Diving", "Seinen", "Shapeshifting", "Ships", "Shogi", "Short-Form Chapter", "Shoujo", "Shounen",
    "Shrine Maiden", "Skateboarding", "Skeleton", "Slapstick", "Slavery", "Snowscape", "Software Development",
    "Space", "Space Opera", "Spearplay", "Steampunk", "Stop Motion", "Suicide", "Sumo",
    "Super Power", "Super Robot", "Superhero", "Surfing", "Surreal Comedy", "Survival", "Swimming",
    "Swordplay", "Table Tennis", "Tanks", "Tanned Skin", "Teacher", "Teens' Love", "Tennis", "Terrorism",
    "Time Loop", "Time Manipulation", "Time Skip", "Tomboy", "Torture", "Tragedy", "Trains",
    "Travel", "Triads", "Tsundere", "Twins", "Unrequited Love", "Urban", "Urban Fantasy",
    "Vampire", "Vertical Video", "Veterinarian", "Video Games", "Vikings", "Villainess", "Virtual World",
    "Vocal Synth", "Volleyball", "VTuber", "War", "Werewolf", "Wilderness", "Witch", "Work", "Wrestling",
    "Writing", "Wuxia", "Yakuza", "Yandere", "Zombie",
]

TAG_PAGE_SIZE = 24


def get_tag_keyboard(page: int = 0, selected: list[str] | None = None) -> InlineKeyboardMarkup:
    selected = selected or []
    rows: list[list[InlineKeyboardButton]] = []
    total_pages = max(1, (len(POPULAR_TAGS) + TAG_PAGE_SIZE - 1) // TAG_PAGE_SIZE)

    start = page * TAG_PAGE_SIZE
    end = start + TAG_PAGE_SIZE
    page_tags = POPULAR_TAGS[start:end]

    for i in range(0, len(page_tags), 2):
        row = []
        tag = page_tags[i]
        mark = "✅ " if tag in selected else ""
        row.append(InlineKeyboardButton(text=f"{mark}{tag}", callback_data=f"tag_{tag}"))
        if i + 1 < len(page_tags):
            tag2 = page_tags[i + 1]
            mark2 = "✅ " if tag2 in selected else ""
            row.append(InlineKeyboardButton(text=f"{mark2}{tag2}", callback_data=f"tag_{tag2}"))
        rows.append(row)

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Prev", callback_data=f"tpage_prev_{page}"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton(text="➡️ More", callback_data=f"tpage_next_{page}"))
    if nav_row:
        rows.append(nav_row)

    action_row = [InlineKeyboardButton(text="⬅️ Genres", callback_data="back_to_genres")]
    if selected:
        action_row.append(InlineKeyboardButton(text="🧹 Clear", callback_data="clear_tags"))
    action_row.append(InlineKeyboardButton(text="🔍 Search", callback_data="search_confirm"))
    rows.append(action_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


# ================== UI FORMATTERS & KEYBOARDS ==================
TYPE_LABELS = {
    "MANGA": "🇯🇵 Manga",
    "WEBTOON": "🇰🇷 Manhwa",
    "MANHUA": "🇨🇳 Manhua",
}

START_TEXT = (
    "<b>What are we reading today?</b>\n"
    "Choose a format to filter by genres and tags, or try your luck with today's top trending picks:"
)

TYPE_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🇯🇵 Manga", callback_data="type_MANGA")],
    [InlineKeyboardButton(text="🇰🇷 Manhwa", callback_data="type_WEBTOON")],
    [InlineKeyboardButton(text="🇨🇳 Manhua", callback_data="type_MANHUA")],
    [InlineKeyboardButton(text="🍀 I'm feeling lucky", callback_data="feeling_lucky")],
])

LUCKY_RESULTS_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="🍀 Lucky Again", callback_data="feeling_lucky"),
        InlineKeyboardButton(text="🔄 New Search", callback_data="restart_search"),
    ]
])

EMPTY_RESULTS_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="⬅️ Edit Tags", callback_data="back_to_tags"),
        InlineKeyboardButton(text="🔄 New Search", callback_data="restart_search"),
    ]
])


def build_results_keyboard(has_more: bool, has_prev: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    nav_row: list[InlineKeyboardButton] = []
    if has_prev:
        nav_row.append(InlineKeyboardButton(text="⬅️ Prev 3", callback_data="prev_results"))
    if has_more:
        nav_row.append(InlineKeyboardButton(text="🎲 Reroll (Next 3)", callback_data="reroll_results"))
    if nav_row:
        rows.append(nav_row)

    rows.append([
        InlineKeyboardButton(text="⬅️ Edit Filters", callback_data="back_to_tags"),
        InlineKeyboardButton(text="🔄 New Search", callback_data="restart_search"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def safe_edit_text(
    message: types.Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    parse_mode: str | None = "HTML",
    disable_web_page_preview: bool | None = True,
) -> bool:
    
    try:
        await message.edit_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode=parse_mode,
            disable_web_page_preview=disable_web_page_preview,
        )
        return True
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return False
        raise


def clean_description(raw_desc: str | None, max_len: int = 220) -> str:
    if not raw_desc:
        return "No synopsis available."
    text = raw_desc.replace("<br>", "\n").replace("</p>", "\n")
    text = html.unescape(TAG_RE.sub("", text)).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return (text[:max_len].rstrip() + "...") if len(text) > max_len else text


def format_genre_prompt(chosen_type: str, selected: list[str], page: int) -> str:
    total_pages = max(1, (len(ORDERED_GENRES) + GENRE_PAGE_SIZE - 1) // GENRE_PAGE_SIZE)
    format_label = TYPE_LABELS.get(chosen_type, chosen_type)
    chosen = html.escape(", ".join(selected)) if selected else "<i>None yet</i>"
    page_info = f" • Page {page + 1}/{total_pages}" if total_pages > 1 else ""
    return (
        f"<b>Step 1/2 — Choose Genres ({len(selected)} selected)</b>\n"
        f"Format: {format_label}\n"
        f"Selected: {chosen}\n\n"
        f"<i>Tap a genre once to toggle it, twice to untoggle or just press 🧹 Clear. {page_info}</i>"
    )


def format_tag_prompt(chosen_type: str, genres: list[str], tags: list[str], page: int) -> str:
    total_pages = max(1, (len(POPULAR_TAGS) + TAG_PAGE_SIZE - 1) // TAG_PAGE_SIZE)
    format_label = TYPE_LABELS.get(chosen_type, chosen_type)
    genre_line = html.escape(", ".join(genres))
    tag_line = html.escape(", ".join(tags)) if tags else "<i>None (optional)</i>"
    return (
        f"<b>Step 2/2 — Refine with Tags ({len(tags)} selected)</b>\n"
        f"Format: {format_label}\n"
        f"Genres: {genre_line}\n"
        f"Tags: {tag_line}\n\n"
        f"<i>Add tags to narrow things down, or tap 🔍 Search now • Page {page + 1}/{total_pages}</i>"
    )


def format_results_message(
    items: list[dict],
    chosen_type: str | None = None,
    genres: list[str] | None = None,
    tags: list[str] | None = None,
    heading: str = "✨ Picks for You",
    subtitle: str | None = None,
    start_rank: int = 1,
    total_count: int | None = None,
) -> str:
    if subtitle is None:
        parts = []
        if chosen_type:
            parts.append(TYPE_LABELS.get(chosen_type, chosen_type))
        if genres:
            parts.append(", ".join(genres))
        if tags:
            shown_tags = ", ".join(tags[:3]) + ("..." if len(tags) > 3 else "")
            parts.append(f"Tags: {shown_tags}")
        if total_count is not None and items:
            end_rank = start_rank + len(items) - 1
            parts.append(f"Showing #{start_rank}–#{end_rank} of {total_count}")
        subtitle = " • ".join(parts)

    lines = [f"<b>{html.escape(heading)}</b>"]
    if subtitle:
        lines.append(f"<i>{html.escape(subtitle)}</i>")

    for offset, item in enumerate(items):
        rank = start_rank + offset
        title_text = html.escape(item["title"])
        title_html = f'<a href="{html.escape(item["url"])}">{title_text}</a>' if item.get("url") else title_text
        score = f"⭐ {item['score']}/100" if item.get("score") else "⭐ N/A"
        status = html.escape((item.get("status") or "UNKNOWN").replace("_", " ").title())
        country_label = {"CN": "Manhua", "KR": "Manhwa", "JP": "Manga"}.get(item.get("country"), "")
        meta_line = f"{score}  •  {status}" + (f"  •  {country_label}" if country_label else "")
        desc = html.escape(clean_description(item.get("description")))

        lines.append(
            f"\n<b>#{rank}. {title_html}</b>\n"
            f"{meta_line}\n"
            f"{desc}"
        )
    return "\n".join(lines)


# ================== API ==================
class AniListAPI:
    def __init__(self):
        self.url = "https://graphql.anilist.co/"
        self.session: aiohttp.ClientSession | None = None

    async def init_session(self):
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()

    async def close_session(self):
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("AniList aiohttp session closed.")

    @staticmethod
    def _parse_media(m: dict) -> dict:
        title_obj = m.get("title") or {}
        cover_obj = m.get("coverImage") or {}
        return {
            "title": title_obj.get("english") or title_obj.get("romaji") or "Untitled",
            "cover": cover_obj.get("large"),
            "description": m.get("description") or "",
            "score": m.get("averageScore"),
            "status": m.get("status"),
            "country": m.get("countryOfOrigin"),
            "format": m.get("format"),
            "url": m.get("siteUrl"),
        }

    async def search_all(
        self,
        genres: list | None = None,
        tags: list | None = None,
        chosen_type: str | None = None,
        sort: str = "POPULARITY_DESC",
        max_pages: int = 3,
    ) -> list[dict]:
        
        await self.init_session()
        per_page = 50

        query = """
        query (
          $genres: [String],
          $tags: [String],
          $country: CountryCode,
          $sort: [MediaSort],
          $page: Int,
          $perPage: Int
        ) {
          Page(page: $page, perPage: $perPage) {
            pageInfo {
              hasNextPage
            }
            media(
              genre_in: $genres,
              tag_in: $tags,
              type: MANGA,
              format_not_in: [NOVEL, ONE_SHOT],
              countryOfOrigin: $country,
              isAdult: false,
              sort: $sort
            ) {
              id
              title { romaji english }
              coverImage { large }
              description
              averageScore
              status
              countryOfOrigin
              format
              siteUrl
            }
          }
        }
        """

        country_map = {
            "MANHUA": "CN",
            "WEBTOON": "KR",
            "MANGA": "JP",
        }
        country = country_map.get(chosen_type) if chosen_type else None

        all_results: list[dict] = []
        page = 1

        try:
            while page <= max_pages:
                variables = {
                    "genres": genres or None,
                    "tags": tags or None,
                    "country": country,
                    "sort": [sort],
                    "page": page,
                    "perPage": per_page,
                }
                payload = {"query": query, "variables": variables}

                async with self.session.post(self.url, json=payload) as response:
                    if response.status != 200:
                        error_body = await response.text()
                        logger.error(f"AniList API Error (page {page}): Status {response.status}. Body: {error_body}")
                        break

                    data = await response.json()
                    if "errors" in data:
                        logger.error(f"GraphQL Error (page {page}): {data['errors']}")
                        break

                    page_data = data.get("data", {}).get("Page") or {}
                    media_list = page_data.get("media") or []
                    page_info = page_data.get("pageInfo") or {}

                    for m in media_list:
                        if country and m.get("countryOfOrigin") != country:
                            continue
                        all_results.append(self._parse_media(m))

                    if not page_info.get("hasNextPage") or not media_list:
                        break

                    page += 1

            return all_results
        except Exception as e:
            logger.exception(f"Critical error querying AniList: {e}")
            return all_results

    async def fetch_trending_pool(self, total: int = 150) -> list[dict]:
        
        await self.init_session()
        per_page = 50
        num_pages = max(1, (total + per_page - 1) // per_page)

        query = """
        query ($page: Int, $perPage: Int) {
          Page(page: $page, perPage: $perPage) {
            media(
              type: MANGA,
              format_not_in: [NOVEL, ONE_SHOT],
              isAdult: false,
              sort: [TRENDING_DESC, POPULARITY_DESC]
            ) {
              id
              title { romaji english }
              coverImage { large }
              description
              averageScore
              status
              countryOfOrigin
              format
              siteUrl
            }
          }
        }
        """

        async def fetch_page(page_num: int) -> list[dict]:
            payload = {
                "query": query,
                "variables": {"page": page_num, "perPage": per_page},
            }
            try:
                async with self.session.post(self.url, json=payload) as response:
                    if response.status != 200:
                        error_body = await response.text()
                        logger.error(f"AniList Trending Error (page {page_num}): {response.status} - {error_body}")
                        return []
                    data = await response.json()
                    if "errors" in data:
                        logger.error(f"GraphQL Error (page {page_num}): {data['errors']}")
                        return []

                    media_list = data.get("data", {}).get("Page", {}).get("media", [])
                    return [self._parse_media(m) for m in media_list]
            except Exception as e:
                logger.exception(f"Error fetching trending page {page_num}: {e}")
                return []

        pages = await asyncio.gather(*(fetch_page(p) for p in range(1, num_pages + 1)))

        seen_titles: set[str] = set()
        pool: list[dict] = []
        for page_items in pages:
            for item in page_items:
                if item["title"] not in seen_titles:
                    seen_titles.add(item["title"])
                    pool.append(item)

        logger.info(f"Fetched {len(pool)} unique trending titles from AniList.")
        return pool[:total]


anilist = AniListAPI()


# ================== HANDLERS ==================
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    logger.info(f"User {message.from_user.id} started a search.")

    await message.answer(
        START_TEXT,
        reply_markup=TYPE_KEYBOARD,
        parse_mode="HTML",
    )
    await state.set_state(Form.waiting_for_type)


@dp.callback_query(F.data == "restart_search")
async def restart_search(callback_query: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Form.waiting_for_type)
    await safe_edit_text(
        callback_query.message,
        START_TEXT,
        reply_markup=TYPE_KEYBOARD,
    )
    await callback_query.answer()


@dp.callback_query(F.data == "back_to_type")
async def back_to_type(callback_query: types.CallbackQuery, state: FSMContext):
    await state.set_state(Form.waiting_for_type)
    await safe_edit_text(
        callback_query.message,
        START_TEXT,
        reply_markup=TYPE_KEYBOARD,
    )
    await callback_query.answer()


@dp.callback_query(F.data == "feeling_lucky")
async def feeling_lucky(callback_query: types.CallbackQuery, state: FSMContext):
    import random
    logger.info(f"User {callback_query.from_user.id} pressed 'I'm feeling lucky'.")

    data = await state.get_data()
    pool = data.get("lucky_pool", [])
    last_shown = set(data.get("lucky_shown", []))

    if not pool:
        pool = await anilist.fetch_trending_pool(total=150)

    if not pool:
        await safe_edit_text(
            callback_query.message,
            "<b>Couldn't load today's trending picks</b>\n"
            "<i>AniList didn't respond right now. Try again in a moment or start a custom search.</i>",
            reply_markup=LUCKY_RESULTS_KEYBOARD,
        )
        await callback_query.answer("AniList didn't respond — try again.")
        return

    unseen = [item for item in pool if item["title"] not in last_shown]
    if len(unseen) < 3:
        last_shown = set()
        unseen = pool

    picked = random.sample(unseen, min(3, len(unseen)))
    updated_shown = list(last_shown | {item["title"] for item in picked})

    await state.update_data(lucky_pool=pool, lucky_shown=updated_shown)
    await state.set_state(Form.viewing_results)

    text = format_results_message(
        picked,
        heading="🍀 Lucky Picks from Today's Top 150",
        subtitle="Trending across Manga, Manhwa & Manhua on AniList",
        start_rank=1,
    )
    modified = await safe_edit_text(
        callback_query.message,
        text,
        reply_markup=LUCKY_RESULTS_KEYBOARD,
    )
    if modified:
        await callback_query.answer("Here are 3 trending picks!")
    else:
        await callback_query.answer("For more picks — tap again!")


@dp.callback_query(F.data.startswith("type_"))
async def process_type_choice(callback_query: types.CallbackQuery, state: FSMContext):
    chosen_type = callback_query.data.split("_")[1]

    await state.update_data(
        type=chosen_type,
        genres=[],
        tags=[],
        genre_page=0,
        tag_page=0,
        all_results=[],
        result_offset=0,
    )
    await state.set_state(Form.waiting_for_genres)

    logger.info(f"User {callback_query.from_user.id} chose type: {chosen_type}")

    await safe_edit_text(
        callback_query.message,
        format_genre_prompt(chosen_type, [], page=0),
        reply_markup=get_genre_keyboard(page=0, selected=[]),
    )
    await callback_query.answer()


# ----- Genres -----
@dp.callback_query(F.data.startswith("genre_"))
async def toggle_genre(callback_query: types.CallbackQuery, state: FSMContext):
    genre = callback_query.data[len("genre_"):]

    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])
    current_page = data.get("genre_page", 0)

    if genre in selected_genres:
        selected_genres.remove(genre)
        toast = f"Removed: {genre}"
    else:
        selected_genres.append(genre)
        toast = f"Added: {genre}"

    await state.update_data(genres=selected_genres)

    await safe_edit_text(
        callback_query.message,
        format_genre_prompt(chosen_type, selected_genres, current_page),
        reply_markup=get_genre_keyboard(page=current_page, selected=selected_genres),
    )
    await callback_query.answer(toast)


@dp.callback_query(F.data == "clear_genres")
async def clear_genres(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    current_page = data.get("genre_page", 0)

    await state.update_data(genres=[])
    await safe_edit_text(
        callback_query.message,
        format_genre_prompt(chosen_type, [], current_page),
        reply_markup=get_genre_keyboard(page=current_page, selected=[]),
    )
    await callback_query.answer("Cleared all genres")


@dp.callback_query(F.data.startswith("gpage_prev_") | F.data.startswith("gpage_next_"))
async def genre_page_nav(callback_query: types.CallbackQuery, state: FSMContext):
    is_next = callback_query.data.startswith("gpage_next_")
    current_page = int(callback_query.data.split("_")[-1])
    total_pages = max(1, (len(ORDERED_GENRES) + GENRE_PAGE_SIZE - 1) // GENRE_PAGE_SIZE)

    new_page = min(total_pages - 1, current_page + 1) if is_next else max(0, current_page - 1)
    await state.update_data(genre_page=new_page)

    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected = data.get("genres", [])

    await safe_edit_text(
        callback_query.message,
        format_genre_prompt(chosen_type, selected, new_page),
        reply_markup=get_genre_keyboard(page=new_page, selected=selected),
    )
    await callback_query.answer()


# ----- Step Transitions -----
@dp.callback_query(F.data == "to_tags")
async def to_tags(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])

    if not selected_genres:
        await callback_query.answer(
            "Pick at least one genre first so the search isn't too broad.",
            show_alert=True,
        )
        return

    await state.update_data(tags=[], tag_page=0)
    await state.set_state(Form.waiting_for_tags)

    await safe_edit_text(
        callback_query.message,
        format_tag_prompt(chosen_type, selected_genres, [], page=0),
        reply_markup=get_tag_keyboard(page=0, selected=[]),
    )
    await callback_query.answer()


@dp.callback_query(F.data == "back_to_genres")
async def back_to_genres(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected = data.get("genres", [])
    current_page = data.get("genre_page", 0)

    await state.set_state(Form.waiting_for_genres)
    await safe_edit_text(
        callback_query.message,
        format_genre_prompt(chosen_type, selected, current_page),
        reply_markup=get_genre_keyboard(page=current_page, selected=selected),
    )
    await callback_query.answer()


@dp.callback_query(F.data == "back_to_tags")
async def back_to_tags(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])
    selected_tags = data.get("tags", [])
    current_page = data.get("tag_page", 0)

    await state.set_state(Form.waiting_for_tags)
    await safe_edit_text(
        callback_query.message,
        format_tag_prompt(chosen_type, selected_genres, selected_tags, current_page),
        reply_markup=get_tag_keyboard(page=current_page, selected=selected_tags),
    )
    await callback_query.answer()


# ----- Tags -----
@dp.callback_query(F.data.startswith("tag_"))
async def toggle_tag(callback_query: types.CallbackQuery, state: FSMContext):
    tag = callback_query.data[len("tag_"):]

    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_tags = data.get("tags", [])
    current_page = data.get("tag_page", 0)
    selected_genres = data.get("genres", [])

    if tag in selected_tags:
        selected_tags.remove(tag)
        toast = f"Removed tag: {tag}"
    else:
        selected_tags.append(tag)
        toast = f"Added tag: {tag}"

    await state.update_data(tags=selected_tags)

    await safe_edit_text(
        callback_query.message,
        format_tag_prompt(chosen_type, selected_genres, selected_tags, current_page),
        reply_markup=get_tag_keyboard(page=current_page, selected=selected_tags),
    )
    await callback_query.answer(toast)


@dp.callback_query(F.data == "clear_tags")
async def clear_tags(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])
    current_page = data.get("tag_page", 0)

    await state.update_data(tags=[])
    await safe_edit_text(
        callback_query.message,
        format_tag_prompt(chosen_type, selected_genres, [], current_page),
        reply_markup=get_tag_keyboard(page=current_page, selected=[]),
    )
    await callback_query.answer("Cleared all tags")


@dp.callback_query(F.data.startswith("tpage_prev_") | F.data.startswith("tpage_next_"))
async def tag_page_nav(callback_query: types.CallbackQuery, state: FSMContext):
    is_next = callback_query.data.startswith("tpage_next_")
    current_page = int(callback_query.data.split("_")[-1])
    total_pages = max(1, (len(POPULAR_TAGS) + TAG_PAGE_SIZE - 1) // TAG_PAGE_SIZE)

    new_page = min(total_pages - 1, current_page + 1) if is_next else max(0, current_page - 1)
    await state.update_data(tag_page=new_page)

    data = await state.get_data()
    chosen_type = data.get("type", "MANGA")
    selected_tags = data.get("tags", [])
    selected_genres = data.get("genres", [])

    await safe_edit_text(
        callback_query.message,
        format_tag_prompt(chosen_type, selected_genres, selected_tags, new_page),
        reply_markup=get_tag_keyboard(page=new_page, selected=selected_tags),
    )
    await callback_query.answer()


# ----- Ranked Search & Step-Through -----
@dp.callback_query(F.data == "search_confirm")
async def perform_search(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    chosen_type = data.get("type")
    selected_genres = data.get("genres", [])
    selected_tags = data.get("tags", [])

    if not chosen_type:
        await safe_edit_text(
            callback_query.message,
            "Not sure where to start? Pick a format below:",
            reply_markup=TYPE_KEYBOARD,
        )
        await state.set_state(Form.waiting_for_type)
        await callback_query.answer()
        return

    if not selected_genres:
        await callback_query.answer(
            "Please pick at least one genre first.",
            show_alert=True,
        )
        return

    logger.info(f"Ranked Search: Type={chosen_type}, Genres={selected_genres}, Tags={selected_tags}")

    results = await anilist.search_all(
        genres=selected_genres,
        tags=selected_tags,
        chosen_type=chosen_type,
        sort="POPULARITY_DESC",
        max_pages=3,
    )
    results = results[:150]

    if not results:
        format_label = TYPE_LABELS.get(chosen_type, chosen_type)
        tags_summary = html.escape(", ".join(selected_tags)) if selected_tags else "None"
        await safe_edit_text(
            callback_query.message,
            "<b>No matches found</b>\n"
            f"Format: {format_label}\n"
            f"Genres: {html.escape(', '.join(selected_genres))}\n"
            f"Tags: {tags_summary}\n\n"
            "<i>Try removing a few tags or picking broader genres.</i>",
            reply_markup=EMPTY_RESULTS_KEYBOARD,
        )
        await callback_query.answer("No matches found")
        return

    offset = 0
    slice_items = results[offset : offset + BATCH_SIZE]
    has_more = (offset + BATCH_SIZE) < len(results)

    await state.update_data(all_results=results, result_offset=offset)
    await state.set_state(Form.viewing_results)

    await safe_edit_text(
        callback_query.message,
        format_results_message(
            slice_items,
            chosen_type=chosen_type,
            genres=selected_genres,
            tags=selected_tags,
            heading="✨ Top Ranked Matches",
            start_rank=offset + 1,
            total_count=len(results),
        ),
        reply_markup=build_results_keyboard(has_more=has_more, has_prev=False),
    )
    await callback_query.answer(f"Found {len(results)} matching titles!")


@dp.callback_query(F.data == "reroll_results")
async def reroll_results(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    results = data.get("all_results", [])
    current_offset = data.get("result_offset", 0)
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])
    selected_tags = data.get("tags", [])

    if not results:
        await callback_query.answer("Session expired — tap New Search to start again.", show_alert=True)
        return

    next_offset = current_offset + BATCH_SIZE
    if next_offset >= len(results):
        await callback_query.answer("You've reached the end of all matching titles!", show_alert=True)
        return

    slice_items = results[next_offset : next_offset + BATCH_SIZE]
    has_more = (next_offset + BATCH_SIZE) < len(results)
    has_prev = next_offset > 0

    await state.update_data(result_offset=next_offset)

    await safe_edit_text(
        callback_query.message,
        format_results_message(
            slice_items,
            chosen_type=chosen_type,
            genres=selected_genres,
            tags=selected_tags,
            heading="✨ Top Ranked Matches",
            start_rank=next_offset + 1,
            total_count=len(results),
        ),
        reply_markup=build_results_keyboard(has_more=has_more, has_prev=has_prev),
    )
    end_rank = next_offset + len(slice_items)
    await callback_query.answer(f"Showing #{next_offset + 1}–#{end_rank}")


@dp.callback_query(F.data == "prev_results")
async def prev_results(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    results = data.get("all_results", [])
    current_offset = data.get("result_offset", 0)
    chosen_type = data.get("type", "MANGA")
    selected_genres = data.get("genres", [])
    selected_tags = data.get("tags", [])

    if not results:
        await callback_query.answer("Session expired — tap New Search to start again.", show_alert=True)
        return

    prev_offset = max(0, current_offset - BATCH_SIZE)
    slice_items = results[prev_offset : prev_offset + BATCH_SIZE]
    has_more = (prev_offset + BATCH_SIZE) < len(results)
    has_prev = prev_offset > 0

    await state.update_data(result_offset=prev_offset)

    await safe_edit_text(
        callback_query.message,
        format_results_message(
            slice_items,
            chosen_type=chosen_type,
            genres=selected_genres,
            tags=selected_tags,
            heading="✨ Top Ranked Matches",
            start_rank=prev_offset + 1,
            total_count=len(results),
        ),
        reply_markup=build_results_keyboard(has_more=has_more, has_prev=has_prev),
    )
    end_rank = prev_offset + len(slice_items)
    await callback_query.answer(f"Showing #{prev_offset + 1}–#{end_rank}")


@dp.message()
async def unknown_message(message: types.Message):
    await message.reply(
        "Use /start to browse Manga, Manhwa, and Manhua recommendations."
    )


async def main():
    logger.info("Starting bot...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await anilist.close_session()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down.")