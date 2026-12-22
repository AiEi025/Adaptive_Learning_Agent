"""
Adapta - مربی تطبیقی (هر موضوعی)
================================
رابط کاربری Streamlit.

ساختار فایل:
  1) تنظیمات صفحه
  2) تم و CSS
  3) Runner، Repositoryها و Backend
  4) State و توابع کمکی
  5) صفحه ورود / ثبت‌نام
  6) Sidebar
  7) صفحه چت، پروفایل، داشبورد
  8) مسیریابی
"""

import asyncio
import copy
import html as html_lib
import logging
import re
import sys
import uuid

import streamlit as st

from async_runner import AsyncRunner
from db.chat_sessions import ChatSessionsRepository
from db.crud import Crud
from graph.assessment import AssessmentAnswer, AssessmentAttempt
from graph.assessment_service import (
    create_and_save_assessment,
    submit_assessment_attempt,
)

# from file_manager.file_manager import File_Manager

# ============================================================
# 1) PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Adapta",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_NAME = "Adapta"
DEFAULT_CHAT_TITLE = "گفتگوی جدید"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")

# ============================================================
# 2) THEME + CSS
# ============================================================
# رنگ ویجت‌های بومی از .streamlit/config.toml می‌آید.
# قاعده‌ی مهم: به sidebar، header و دکمه‌ی باز/بسته‌ی آن دست نمی‌زنیم،
# و فونت را روی «همه‌ی» المان‌ها اعمال نمی‌کنیم (آیکون‌ها فونت خودشان را دارند).

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;500;700&display=swap');

:root {
    --n-100:#ECEEF3; --n-200:#D9DCE4; --n-300:#BBBFCB; --n-400:#8B90A0;
    --n-500:#6B7080; --n-600:#555A68; --n-700:#444753; --n-800:#363845;
    --n-900:#292B35; --n-950:#1A1B22;
    --g-100:#F2EFD2; --g-200:#E6E0A8; --g-300:#D8CF7A; --g-400:#C8BE60;
    --g-500:#BCB957; --g-950:#2E2C15;
}

/* ---------- فونت (فقط روی متن‌ها) ---------- */
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3,
.stApp h4, .stApp input, .stApp textarea, .stApp button {
    font-family: 'Vazirmatn', system-ui, sans-serif;
}
/* ---------- راست‌به‌چپ و مدیریت هوشمند متن‌های ترکیبی ---------- */
[data-testid="stMain"], [data-testid="stBottom"], [data-testid="stSidebarUserContent"] {
    direction: rtl;
}

/* این بخش جدید مشکل ترکیب فارسی و انگلیسی را حل می‌کند */
.stMarkdown p, 
.stMarkdown li, 
.stMarkdown h1, 
.stMarkdown h2, 
.stMarkdown h3, 
.stMarkdown h4, 
[data-testid="stChatMessage"] p {
    unicode-bidi: plaintext; /* تشخیص خودکار جهت متن بر اساس اولین حرف */
    text-align: start;       /* تراز کردن متن به سمت راست یا چپ بر اساس جهت تشخیص داده شده */
}

/* کدها همیشه باید انگلیسی، چپ‌چین و از چپ به راست باشند */
pre, code, pre *, code * { 
    direction: ltr !important; 
    text-align: left !important; 
    unicode-bidi: normal !important;
}

#MainMenu, footer { visibility: hidden; }
.block-container { max-width: 860px; padding-top: 2rem; padding-bottom: 8rem; }

/* ---------- آیکون‌ها ---------- */
[data-testid="stIconMaterial"] { color: var(--g-400); }
[data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"],
button[kind="primary"] [data-testid="stIconMaterial"] { color: var(--n-950); }

/* ---------- دکمه‌ها ---------- */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"],
button[kind="primary"] {
    background: var(--g-400); color: var(--n-950); border: 1px solid var(--g-400);
    font-weight: 700; border-radius: 12px;
}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover,
button[kind="primary"]:hover { background: var(--g-300); border-color: var(--g-300); color: var(--n-950); }
[data-testid="stBaseButton-secondary"], button[kind="secondary"] {
    background: transparent; color: var(--n-200);
    border: 1px solid var(--n-700); border-radius: 12px;
}
[data-testid="stBaseButton-secondary"]:hover, button[kind="secondary"]:hover {
    border-color: var(--g-400); color: var(--g-200); background: var(--n-800);
}

/* ---------- sidebar (فقط رنگ) ---------- */
section[data-testid="stSidebar"] { background: var(--n-950); }

/* ---------- برند ---------- */
.brand { display:flex; align-items:center; gap:.6rem; margin:0; }
.brand-dot {
    width:14px; height:14px; border-radius:4px; background: var(--g-400);
    box-shadow: 0 0 0 4px var(--g-950);
}
.brand-name { font-size:1.5rem; font-weight:700; color: var(--n-100); }
.brand-tag { margin:.35rem 0 0 0; font-size:.85rem; color: var(--n-400); }

/* ---------- ورودی‌ها ---------- */
[data-testid="stTextInput"] input {
    background: var(--n-950); border: 1px solid var(--n-700);
    color: var(--n-100); border-radius: 12px;
}
[data-testid="stTextInput"] input:focus { border-color: var(--g-400); box-shadow: 0 0 0 1px var(--g-400); }

/* ---------- پیام‌های چت ---------- */
[data-testid="stChatMessage"] { background: transparent; border-radius: 14px; padding: .9rem 1rem; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) { background: var(--n-800); }

/* ---------- چت‌باکس شناور ---------- */
[data-testid="stBottom"] > div { background: transparent !important; }
[data-testid="stChatInput"] {
    max-width: 820px; margin: 0 auto 1.1rem auto;
    background: var(--n-800); border: 1px solid var(--n-600);
    border-radius: 20px; box-shadow: 0 12px 32px rgba(0,0,0,.40);
}
[data-testid="stChatInput"]:focus-within { border-color: var(--g-400); }
[data-testid="stChatInput"] textarea { color: var(--n-100); }
[data-testid="stChatInputSubmitButton"] { color: var(--g-400); }

/* ---------- پروفایل ---------- */
.avatar {
    width:64px; height:64px; border-radius:50%; background: var(--g-950);
    border:2px solid var(--g-400); color: var(--g-300);
    display:flex; align-items:center; justify-content:center;
    font-size:1.6rem; font-weight:700;
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
/* ---------- دکمه پروفایل کاربر در سایدبار ---------- */
/* هدف قرار دادن دکمه با استفاده از کلید آن */
div[class*="st-key-nav_profile"] button {
    border-radius: 50px !important; /* گرد کردن کامل دکمه */
    padding: 8px 16px !important; /* فاصله داخلی مناسب */
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important; /* چیدمان از سمت راست (به خاطر RTL) */
    gap: 10px !important; /* فاصله بین آیکون و متن */
    background-color: var(--n-800) !important; /* رنگ پس‌زمینه ملایم */
    border: 1px solid var(--n-600) !important; /* حاشیه ملایم */
    color: var(--n-100) !important;
}

/* استایل هاور (وقتی موس روی دکمه می‌رود) */
div[class*="st-key-nav_profile"] button:hover {
    border-color: var(--g-400) !important;
    color: var(--g-200) !important;
}

/* تنظیم فاصله متن داخل دکمه */
div[class*="st-key-nav_profile"] button p {
    margin: 0 !important;
    font-weight: 500 !important;
    font-size: 0.95rem !important;
}

/* اگر دکمه در حالت فعال (Primary) بود */
div[class*="st-key-nav_profile"] button[kind="primary"] {
    background-color: var(--g-400) !important;
    color: var(--n-950) !important;
    border-color: var(--g-400) !important;
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def html(s: str) -> str:
    """HTML چندخطی را فشرده می‌کند تا Markdown آن را کد تلقی نکند."""
    return "".join(line.strip() for line in s.strip().splitlines())


# ============================================================
# 3) RUNNER + REPOSITORIES + BACKEND
# ============================================================
# - AsyncRunner (async_runner.py): پل async + graph (checkpointer / store) + حافظه‌ی یادگیرنده
# - Crud (db/crud.py): کاربران (ورود، ثبت‌نام، پروفایل)
# - ChatSessionsRepository (db/chat_sessions.py): فهرست گفتگوهای هر کاربر
# - AdaptaBackend: لایه‌ی نازکی که رابط کاربری با آن صحبت می‌کند

logger = logging.getLogger("adapta")


class AdaptaBackend:
    def __init__(self, runner: AsyncRunner, chat_sessions: ChatSessionsRepository):
        self.runner = runner
        self.chat_sessions = chat_sessions

    # ---------------- گفتگوها ----------------
    async def list_chats(self, user_id: str) -> list:
        return await self.chat_sessions.list_chats(user_id)

    async def create_chat(self, user_id: str, thread_id: str, title: str):
        return await self.chat_sessions.create_chat(user_id, thread_id, title)

    async def rename_chat(self, user_id: str, thread_id: str, title: str):
        return await self.chat_sessions.rename_chat(user_id, thread_id, title)

    async def update_chat_activity(self, user_id: str, thread_id: str):
        await self.chat_sessions.update_chat_activity(user_id, thread_id)
    
    
    async def record_assessment_mastery(
        self,
        user_id: str,
        assessment,
        result,
        attempt_id: str,
        thread_id: str = "",
    ):
        return await self.runner.record_assessment_mastery(
            user_id=user_id,
            assessment=assessment,
            result=result,
            attempt_id=attempt_id,
            thread_id=thread_id,
        )

    async def delete_chat(self, user_id: str, thread_id: str):
        # حذف نرم از chat_sessions؛ فقط اگر گفتگو مال همین کاربر بود checkpointها هم پاک می‌شوند
        deleted = await self.chat_sessions.delete_chat(user_id, thread_id)
        if deleted:
            await self.runner.delete_thread(thread_id)

    # ---------------- پیام‌ها و Agent ----------------
    async def get_chat_messages(self, thread_id: str) -> list:
        return await self.runner.get_chat_messages(thread_id)

    async def generate_title(self, user_input: str) -> str:
        return await self.runner.generate_title(user_input)

    async def run_agent(self, user: dict, thread_id: str, user_input: str,
                        has_files: bool = False) -> str:
        return await self.runner.run_graph(user["id"], thread_id, user_input, has_files=has_files)

    # ---------------- حافظه‌ی یادگیرنده ----------------
    async def get_learner_memory(self, user_id: str) -> list:
        return await self.runner.get_learner_memory(user_id)

    async def reset_learner_memory(self, user_id: str, subject: str):
        await self.runner.reset_learner_memory(user_id, subject)
    # ---------------- آزمون‌ها ----------------

    async def save_assessment(self, assessment):
        await self.runner.save_assessment(assessment)

    async def get_assessment(self, assessment_id: str):
        return await self.runner.get_assessment(assessment_id)

    async def create_assessment_attempt(self, attempt):
        await self.runner.create_assessment_attempt(attempt)

    async def get_assessment_attempt(self, attempt_id: str, user_id: str):
        return await self.runner.get_assessment_attempt(attempt_id, user_id)

    async def save_assessment_attempt(self, attempt):
        return await self.runner.save_assessment_attempt(attempt)

    async def get_assessment_history(
        self,
        user_id: str,
        assessment_id: str | None = None,
        limit: int = 50,
    ):
        return await self.runner.get_assessment_history(
            user_id=user_id,
            assessment_id=assessment_id,
            limit=limit,
        )

    async def get_dashboard_data(self, user_id: str) -> dict:
        data = await self.runner.get_dashboard_data(user_id)
        data["chats"] = await self.chat_sessions.list_chats(user_id)
        return data

# @st.cache_resource
# def get_file_manager():
#     return File_Manager()

# file_manager = get_file_manager()

if sys.platform == "win32":
    asyncio.set_event_loop_policy(
        asyncio.WindowsSelectorEventLoopPolicy()
    )

@st.cache_resource
def get_async_runner() -> AsyncRunner:
    return AsyncRunner()


runner = get_async_runner()


def run(coro):
    return runner.run(coro)


@st.cache_resource
def get_chat_sessions() -> ChatSessionsRepository:
    repo = ChatSessionsRepository()
    runner.run(repo.open())  # pool روی loop پس‌زمینه باز می‌شود
    return repo


@st.cache_resource
def get_crud() -> Crud:
    async def _make():
        c = Crud()
        await c.open()  # pool روی loop پس‌زمینه باز می‌شود
        return c

    return runner.run(_make())


@st.cache_resource
def get_backend() -> AdaptaBackend:
    return AdaptaBackend(runner, get_chat_sessions())


crud = get_crud()
backend = get_backend()


def show_db_error():
    """پیام ساده به کاربر؛ خطای واقعی (traceback) در ترمینال چاپ می‌شود.
    باید داخل بلاک except صدا زده شود."""
    logger.exception("خطای دیتابیس / Crud")
    st.error("مشکلی در انجام عملیات پیش آمد. کمی بعد دوباره امتحان کن.")


def to_app_user(row: dict) -> dict:
    """ستون‌های جدول users را به قالبی که رابط انتظار دارد تبدیل می‌کند."""
    return {
        "id": str(row.get("id", row["user_name"])),
        "username": row["user_name"],
        "created_at": row.get("created_at"),
    }


# ============================================================
# 4) STATE + HELPERS
# ============================================================
# user          : کاربر واردشده (None = وارد نشده)
# chats         : {thread_id: {title, created_at, updated_at}} به ترتیب جدیدترین
# messages      : کش پیام‌ها {thread_id: [...]}
# *_dirty       : فقط وقتی True است از دیتابیس دوباره می‌خوانیم
#                 (در نمونه‌ی قبلی هر rerun دو بار به دیتابیس می‌رفتیم)
# توجه: با refresh مرورگر نشست پاک می‌شود. cookie بعداً اضافه می‌شود.

DEFAULTS = {
    "user": None,
    "chats": {},
    "chats_dirty": True,
    "active_chat_id": None,
    "messages": {},
    "learner": [],
    "learner_dirty": True,
    "view": "chat",
    "pending_prompt": None,
    "uploaded_files": {},
}
for _k, _v in DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = copy.deepcopy(_v)


def logout():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()


def refresh_chats(user):
    rows = run(backend.list_chats(user["id"]))
    st.session_state.chats = {
        str(r["thread_id"]): {"title": r["title"], "created_at": r["created_at"],
                              "updated_at": r["updated_at"]}
        for r in rows
    }
    st.session_state.chats_dirty = False


def create_new_chat(user, force: bool = False):
    """یک گفتگوی خالی کافی است؛ اگر همین الان یکی باز است، دومی نمی‌سازیم."""
    chats = st.session_state.chats
    active = st.session_state.active_chat_id
    if (not force and active in chats
            and chats[active]["title"] == DEFAULT_CHAT_TITLE):
        st.session_state.view = "chat"
        return
    chat_id = str(uuid.uuid4())
    run(backend.create_chat(user["id"], chat_id, DEFAULT_CHAT_TITLE))
    st.session_state.messages[chat_id] = []
    st.session_state.active_chat_id = chat_id
    st.session_state.chats_dirty = True
    st.session_state.view = "chat"


def ensure_active_chat(user):
    """چت‌ها را (در صورت نیاز) تازه می‌کند و چت فعالِ معتبر تضمین می‌کند."""
    if st.session_state.chats_dirty:
        refresh_chats(user)
    if not st.session_state.chats:
        create_new_chat(user, force=True)
        refresh_chats(user)
    if st.session_state.active_chat_id not in st.session_state.chats:
        st.session_state.active_chat_id = next(iter(st.session_state.chats))


def get_messages(chat_id: str) -> list:
    cache = st.session_state.messages
    if chat_id not in cache:
        cache[chat_id] = run(backend.get_chat_messages(chat_id))
    return cache[chat_id]


def get_learner(user) -> list:
    if st.session_state.learner_dirty:
        try:
            st.session_state.learner = run(backend.get_learner_memory(user["id"]))
        except Exception:
            # خرابی حافظه نباید کل صفحه را از کار بیندازد
            logger.exception("loading learner memory failed")
            st.session_state.learner = []
        st.session_state.learner_dirty = False
    return st.session_state.learner


# ============================================================
# 5) AUTH PAGE
# ============================================================


def render_assessment_setup(user):
    purpose = st.session_state.pending_assessment_purpose

    if purpose not in {"placement", "learning"}:
        return False

    learner = get_learner(user) or []

    st.markdown("## Start an Assessment")

    subjects = list(dict.fromkeys(
        item["subject"]
        for item in learner
        if item.get("subject")
    ))

    # Placement Assessment
    if purpose == "placement":
        st.write(
            "Choose a subject to assess your current knowledge. "
            "The assessment will start with easier questions "
            "and gradually progress to harder questions."
        )

        subject_options = ["Other subject"] + subjects

        selected_subject = st.selectbox(
            "Subject",
            subject_options,
            key="placement_subject",
        )

        if selected_subject == "Other subject":
            subject = st.text_input(
                "Enter a subject",
                key="placement_custom_subject",
            )
        else:
            subject = selected_subject

        st.caption(
            "No prior level selection is required. "
            "The assessment will cover the subject broadly."
        )

        topics = []
        topic = ""
        level = "Adaptive"

    # Learning Assessment
    else:
        st.write("Assess what you have learned with Adapta.")

        if not subjects:
            st.info(
                "No learning history is available yet. "
                "Start learning a subject before taking this assessment."
            )

            if st.button("Cancel", key="cancel_assessment_setup"):
                st.session_state.pending_assessment_purpose = None
                st.session_state.assessment_setup = None
                st.rerun()

            return True

        assessment_mode = st.radio(
            "How would you like to select assessment topics?",
            [
                "Use my learning history",
                "Choose topics manually",
            ],
            key="learning_assessment_mode",
        )

        subject = st.selectbox(
            "Subject",
            subjects,
            key="learning_assessment_subject",
        )

        subject_data = next(
            item for item in learner
            if item.get("subject") == subject
        )

        mastery = subject_data.get("mastery") or {}
        roadmap = subject_data.get("roadmap") or []

        demonstrated_topics = [
            topic_name
            for topic_name, data in mastery.items()
            if isinstance(data, dict)
            and data.get("attempts", 0) > 0
        ]

        if assessment_mode == "Use my learning history":
            st.caption(
                "Select topics with a recorded history of actual practice."
            )

            if not demonstrated_topics:
                st.info(
                    "No topics with demonstrated practice "
                    "are available for this subject yet."
                )
                topics = []
            else:
                topics = st.multiselect(
                    "Topics",
                    options=demonstrated_topics,
                    default=demonstrated_topics,
                    key="learning_history_topics",
                )

        else:
            st.caption(
                "Choose topics from your learning roadmap "
                "or enter additional topics."
            )

            manual_topic_options = list(dict.fromkeys(
                [
                    item["topic"]
                    for item in roadmap
                    if item.get("topic")
                ] + list(mastery.keys())
            ))

            topics = st.multiselect(
                "Topics",
                options=manual_topic_options,
                key="learning_manual_topics",
            )

            custom_topics = st.text_input(
                "Additional topics (comma-separated)",
                key="learning_custom_topics",
            )

            if custom_topics.strip():
                additional_topics = [
                    item.strip()
                    for item in custom_topics.split(",")
                    if item.strip()
                ]

                existing_topics = {
                    existing.casefold() for existing in topics
                }

                for item in additional_topics:
                    if item.casefold() not in existing_topics:
                        topics.append(item)
                        existing_topics.add(item.casefold())

        topic = ", ".join(topics)
        level = "Learned content"

    # Assessment Preferences
    st.divider()
    st.markdown("### Assessment Preferences")

    approach_labels = {
        "Balanced": "balanced",
        "Conceptual and deep understanding": "conceptual",
        "Practical and problem-oriented": "practical",
        "Challenging and advanced": "challenging",
        "Custom approach": "custom",
    }

    selected_approach_label = st.selectbox(
        "Assessment approach",
        options=list(approach_labels.keys()),
        index=0,
        key="assessment_approach",
    )

    approach = approach_labels[selected_approach_label]

    question_type_labels = {
        "Multiple choice": "multiple_choice",
        "Short answer": "short_answer",
        "Essay": "essay",
        "Practical": "practical",
        "Coding": "coding",
    }

    selected_question_type_labels = st.multiselect(
        "Question types",
        options=list(question_type_labels.keys()),
        default=["Multiple choice"],
        key="assessment_question_types",
    )

    question_types = [
        question_type_labels[label]
        for label in selected_question_type_labels
    ]

    question_count = st.slider(
        "Number of questions",
        min_value=1,
        max_value=20,
        value=5,
        step=1,
        key="assessment_question_count",
    )

    custom_instructions = st.text_area(
        "Additional instructions (optional)",
        placeholder=(
            "For example: Focus on analyzing SQL queries, "
            "finding errors, and solving real-world problems."
        ),
        key="assessment_custom_instructions",
    )

    if approach == "custom":
        st.caption(
            "Describe your preferred assessment approach "
            "in the additional instructions field."
        )

    # Start / Cancel
    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Start Assessment",
            type="primary",
            use_container_width=True,
            key="start_assessment",
        ):
            if not subject.strip():
                st.error("Please enter or select a subject.")
                return True

            if purpose == "learning" and not topics:
                st.error("Please select at least one topic.")
                return True

            if not question_types:
                st.error("Please select at least one question type.")
                return True

            if approach == "custom" and not custom_instructions.strip():
                st.error(
                    "Please describe your preferred assessment approach."
                )
                return True

            st.session_state.assessment_setup = {
                "purpose": purpose,
                "subject": subject.strip(),
                "topics": topics,
                "topic": topic,
                "level": level,
                "approach": approach,
                "question_types": question_types,
                "question_count": question_count,
                "custom_instructions": custom_instructions.strip(),
            }

            st.session_state.pending_assessment_purpose = None
            st.rerun()

    with col2:
        if st.button(
            "Cancel",
            use_container_width=True,
            key="cancel_assessment",
        ):
            st.session_state.pending_assessment_purpose = None
            st.session_state.assessment_setup = None
            st.rerun()

    return True


def render_assessment_start(user, chat_id):
    setup = st.session_state.assessment_setup

    if not setup:
        return

    try:
        assessment_id = st.session_state.get(
            "assessment_start_assessment_id"
        )

        if assessment_id:
            assessment = run(
                backend.get_assessment(assessment_id)
            )
        else:
            with st.spinner("Generating your assessment..."):
                assessment = run(
                    create_and_save_assessment(
                        backend=backend,
                        purpose=setup["purpose"],
                        subject=setup["subject"],
                        topic=setup.get("topic", ""),
                        level=setup.get("level", "Beginner"),
                        question_count=setup.get("question_count", 5),
                        approach=setup.get("approach", "balanced"),
                        question_types=setup.get(
                            "question_types",
                            ["multiple_choice"],
                        ),
                        custom_instructions=setup.get(
                            "custom_instructions",
                            "",
                        ),
                    )
                )

            st.session_state.assessment_start_assessment_id = (
                assessment.id
            )

        if assessment is None:
            raise ValueError("The assessment could not be loaded.")

        attempt_id = st.session_state.get(
            "assessment_start_attempt_id"
        )

        attempt = None

        if attempt_id:
            attempt = run(
                backend.get_assessment_attempt(
                    attempt_id,
                    user["id"],
                )
            )

        if attempt is None:
            attempt = AssessmentAttempt(
                id=str(uuid.uuid4()),
                assessment_id=assessment.id,
                user_id=user["id"],
                thread_id=chat_id,
                status="in_progress",
            )

            st.session_state.assessment_start_attempt_id = (
                attempt.id
            )

            run(
                backend.create_assessment_attempt(attempt)
            )

        st.session_state.active_assessment_id = assessment.id
        st.session_state.active_assessment_attempt_id = attempt.id

        st.session_state.assessment_setup = None
        st.session_state.pop("assessment_start_assessment_id", None)
        st.session_state.pop("assessment_start_attempt_id", None)

        st.rerun()

    except Exception as exc:
        logger.exception("Failed to start assessment.")
        st.error("The assessment could not be started.")

        with st.expander("Error details"):
            st.code(repr(exc))
            
            
def render_brand(tagline: bool = True):
    tag = '<p class="brand-tag">مربی تطبیقی؛ هر چیزی که می‌خواهی یاد بگیری</p>' if tagline else ""
    st.markdown(
        html(f'<div class="brand"><span class="brand-dot"></span>'
             f'<span class="brand-name">{APP_NAME}</span></div>{tag}'),
        unsafe_allow_html=True,
    )


def validate_registration(username: str, password: str, confirm: str) -> list:
    errors = []
    if not USERNAME_RE.match(username.strip()):
        errors.append("نام کاربری باید ۳ تا ۲۰ کاراکتر و فقط شامل حرف انگلیسی، عدد و _ باشد.")
    if len(password) < 8:
        errors.append("رمز عبور باید حداقل ۸ کاراکتر باشد.")
    if password != confirm:
        errors.append("تکرار رمز عبور با رمز عبور یکسان نیست.")
    return errors


def sign_in(user: dict):
    for k in ("chats", "messages", "learner"):
        st.session_state[k] = copy.deepcopy(DEFAULTS[k])
    st.session_state.chats_dirty = True
    st.session_state.learner_dirty = True
    st.session_state.active_chat_id = None
    st.session_state.view = "chat"
    st.session_state.user = user
    st.rerun()


def render_auth():
    # عمداً چیزی داخل st.sidebar نمی‌گذاریم؛ Streamlit خودش sidebar خالی را نشان نمی‌دهد.
    _, col, _ = st.columns([1, 1.6, 1])
    with col:
        render_brand()
        st.write("")
        tab_login, tab_register = st.tabs(["ورود", "ثبت‌نام"])

        with tab_login, st.form("login_form"):
                username = st.text_input("نام کاربری", key="login_username")
                password = st.text_input("رمز عبور", type="password", key="login_password")
                submitted = st.form_submit_button("ورود", type="primary", use_container_width=True)
                if submitted:
                    if not username.strip() or not password:
                        st.error("نام کاربری و رمز عبور را وارد کن.")
                    else:
                        with st.spinner("در حال بررسی اطلاعات..."):
                            try:
                                row = run(crud.authenticate(username, password))
                            except Exception:
                                show_db_error()
                            else:
                                if row:
                                    sign_in(to_app_user(row))
                                else:
                                    st.error("نام کاربری یا رمز عبور درست نیست. اگر حساب نداری از تب ثبت‌نام بساز.")
        with tab_register:
            with st.form("register_form"):
                username = st.text_input(
                    "نام کاربری", key="reg_username",
                    help="۳ تا ۲۰ کاراکتر: حرف انگلیسی، عدد و _",
                )
                password = st.text_input("رمز عبور", type="password", key="reg_password",
                                         help="حداقل ۸ کاراکتر")
                confirm = st.text_input("تکرار رمز عبور", type="password", key="reg_confirm")
                submitted = st.form_submit_button("ساخت حساب", type="primary",
                                                  use_container_width=True)
            if submitted:
                errors = validate_registration(username, password, confirm)
                for e in errors:
                    st.error(e)
                if not errors:
                    with st.spinner("در حال ساخت حساب..."):
                        try:
                            row = run(crud.register(username, password))
                        except ValueError:
                            st.error("این نام کاربری قبلاً گرفته شده؛ نام دیگری انتخاب کن.")
                        except Exception:
                            show_db_error()
                        else:
                            sign_in(to_app_user(row))

# ============================================================
# 6) SIDEBAR
# ============================================================


def render_sidebar(user):
    with st.sidebar:
        render_brand(tagline=False)
        st.write("")

        if st.button("گفتگوی جدید", icon=":material/add:", type="primary",
                     use_container_width=True, key="new_chat"):
            create_new_chat(user)
            st.rerun()

        if st.button("داشبورد", icon=":material/monitoring:",
                     use_container_width=True, key="nav_dashboard"):
            st.session_state.view = "dashboard"
            st.rerun()
        
        # if st.button(
        # "آزمون‌ها",
        # icon=":material/quiz:",
        # use_container_width=True,
        # key="nav_assessment",
        # type="primary" if st.session_state.view == "assessment" else "secondary",
        # ):
            # st.session_state.view = "assessment"
            st.rerun()

        st.divider()
        st.caption("تاریخچه‌ی گفتگوها")

        in_chat_view = st.session_state.view == "chat"
        for chat_id, chat in st.session_state.chats.items():
            title = chat["title"].strip() or DEFAULT_CHAT_TITLE
            if len(title) > 28:
                title = title[:28] + "…"
            is_active = in_chat_view and chat_id == st.session_state.active_chat_id

            c_open, c_menu = st.columns([5, 1], vertical_alignment="center")
            with c_open:
                if st.button(title, key=f"chat_{chat_id}", use_container_width=True,
                             icon=":material/chat_bubble:",
                             type="primary" if is_active else "secondary"):
                    st.session_state.active_chat_id = chat_id
                    st.session_state.view = "chat"
                    st.rerun()
            with c_menu, st.popover("⋮", use_container_width=True):
                st.caption("این گفتگو برای همیشه حذف می‌شود.")
                if st.button("حذف گفتگو", key=f"del_{chat_id}", type="primary",
                             icon=":material/delete:", use_container_width=True):
                    run(backend.delete_chat(user["id"], chat_id))
                    st.session_state.messages.pop(chat_id, None)
                    st.session_state.chats_dirty = True
                    if chat_id == st.session_state.active_chat_id:
                        st.session_state.active_chat_id = None
                    st.rerun()

        st.divider()
        if st.button(user["username"], icon=":material/person:", use_container_width=True,
                     key="nav_profile",
                     type="primary" if st.session_state.view == "profile" else "secondary"):
            st.session_state.view = "profile"
            st.rerun()


# ============================================================
# 7) VIEWS
# ============================================================
def render_assessment_result(assessment, attempt):
    result = attempt.result

    if result is None:
        st.error("The assessment result is not available.")
        return

    st.markdown(f"## {assessment.title}")
    st.caption(f"Subject: {assessment.subject}")

    st.success("Assessment completed.")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Score",
        f"{result.score_percent:.1f}%",
    )

    col2.metric(
        "Earned Points",
        f"{result.earned_points:g}",
    )

    col3.metric(
        "Total Points",
        f"{result.total_points:g}",
    )

    st.progress(result.score_percent / 100)

    if result.summary:
        st.markdown("### Overall Feedback")
        st.write(result.summary)

    if result.strengths:
        st.markdown("### Strengths")
        for item in result.strengths:
            st.markdown(f"- {item}")

    if result.weaknesses:
        st.markdown("### Areas to Improve")
        for item in result.weaknesses:
            st.markdown(f"- {item}")

    if result.recommendations:
        st.markdown("### Learning Recommendations")
        for item in result.recommendations:
            st.markdown(f"- {item}")

    st.divider()
    st.markdown("### Question Review")

    question_map = {
        question.id: question
        for question in assessment.questions
    }

    answer_map = {
        answer.question_id: answer
        for answer in attempt.answers
    }

    result_map = {
        item.question_id: item
        for item in result.question_results
    }

    for index, question in enumerate(
        assessment.questions,
        start=1,
    ):
        question_result = result_map.get(question.id)
        answer = answer_map.get(question.id)

        with st.expander(
            f"Question {index} — "
            f"{question_result.earned_points:g}/"
            f"{question.points:g} points"
            if question_result
            else f"Question {index}"
        ):
            st.write(question.prompt)

            if question.type == "multiple_choice":
                selected_id = (
                    answer.selected_option_id
                    if answer
                    else None
                )

                selected_option = next(
                    (
                        option
                        for option in question.options
                        if option.id == selected_id
                    ),
                    None,
                )

                correct_option = next(
                    (
                        option
                        for option in question.options
                        if option.id == question.correct_option_id
                    ),
                    None,
                )

                st.markdown("**Your answer:**")
                st.write(
                    selected_option.text
                    if selected_option
                    else "Not answered"
                )

                st.markdown("**Correct answer:**")
                st.write(
                    correct_option.text
                    if correct_option
                    else "Not available"
                )

            elif question.type == "coding":
                st.markdown("**Your code:**")
                st.code(
                    answer.code or ""
                    if answer
                    else "",
                    language="python",
                )

            else:
                st.markdown("**Your answer:**")
                st.write(
                    answer.answer_text or ""
                    if answer
                    else "Not answered"
                )

            if question_result:
                st.markdown("**Points earned:**")
                st.write(
                    f"{question_result.earned_points:g} / "
                    f"{question_result.max_points:g}"
                )

                if question_result.feedback:
                    st.markdown("**Feedback:**")
                    st.write(question_result.feedback)

                if question_result.criterion_scores:
                    st.markdown("**Rubric evaluation:**")

                    criterion_map = {
                        criterion.id: criterion
                        for criterion in question.rubric
                    }

                    for score in question_result.criterion_scores:
                        criterion = criterion_map.get(
                            score.criterion_id
                        )

                        criterion_name = (
                            criterion.description
                            if criterion
                            else score.criterion_id
                        )

                        st.write(
                            f"- {criterion_name}: "
                            f"{score.earned_points:g} / "
                            f"{criterion.max_points:g}"
                            if criterion
                            else f"- {criterion_name}: "
                            f"{score.earned_points:g}"
                        )

            if question.explanation:
                st.markdown("**Explanation:**")
                st.write(question.explanation)

    st.divider()

    if st.button(
        "Back to Chat",
        key=f"assessment_back_{attempt.id}",
        use_container_width=True,
    ):
        st.session_state.active_assessment_id = None
        st.session_state.active_assessment_attempt_id = None
        st.rerun()
        
def render_active_assessment(user):
    assessment_id = st.session_state.get(
        "active_assessment_id"
    )
    attempt_id = st.session_state.get(
        "active_assessment_attempt_id"
    )

    if not assessment_id or not attempt_id:
        return

    try:
        assessment = run(
            backend.get_assessment(assessment_id)
        )

        attempt = run(
            backend.get_assessment_attempt(
                attempt_id,
                user["id"],
            )
        )

        if assessment is None or attempt is None:
            st.error("The assessment could not be loaded.")
            return
        
        
        logger.info(
        "ASSESSMENT DEBUG: id=%s status=%s result=%s answers=%s",
        attempt.id,
        attempt.status,
        attempt.result,
        len(attempt.answers),
            )
        
        
        if attempt.status == "completed":
            render_assessment_result(assessment, attempt)
            return

        if attempt.status != "in_progress":
            st.warning("This assessment attempt is no longer active.")
            return

        st.markdown(f"## {assessment.title}")
        st.caption(f"Subject: {assessment.subject}")

        if assessment.topic:
            st.caption(f"Topics: {assessment.topic}")

        if assessment.instructions:
            st.write(assessment.instructions)

        st.divider()

        existing_answers = {
            answer.question_id: answer
            for answer in attempt.answers
        }

        answer_updates = {}

        for index, question in enumerate(
            assessment.questions,
            start=1,
        ):
            st.markdown(f"### Question {index}")
            st.write(question.prompt)
            st.caption(f"Points: {question.points}")

            previous_answer = existing_answers.get(question.id)

            if question.type == "multiple_choice":
                options = question.options

                option_labels = {
                    option.text: option.id
                    for option in options
                }

                option_texts = [
                    option.text
                    for option in options
                ]

                previous_text = None

                if (
                    previous_answer
                    and previous_answer.selected_option_id
                ):
                    previous_option = next(
                        (
                            option
                            for option in options
                            if option.id
                            == previous_answer.selected_option_id
                        ),
                        None,
                    )

                    if previous_option:
                        previous_text = previous_option.text

                selected_text = st.radio(
                    "Select your answer",
                    option_texts,
                    index=(
                        option_texts.index(previous_text)
                        if previous_text in option_texts
                        else None
                    ),
                    key=f"assessment_{attempt_id}_{question.id}",
                )

                answer_updates[question.id] = {
                    "selected_option_id": (
                        option_labels.get(selected_text)
                        if selected_text is not None
                        else None
                    ),
                    "answer_text": None,
                    "code": None,
                }

            elif question.type == "short_answer":
                answer_text = st.text_input(
                    "Your answer",
                    value=(
                        previous_answer.answer_text or ""
                        if previous_answer
                        else ""
                    ),
                    key=f"assessment_{attempt_id}_{question.id}",
                )

                answer_updates[question.id] = {
                    "selected_option_id": None,
                    "answer_text": answer_text,
                    "code": None,
                }

            elif question.type in {"essay", "practical"}:
                answer_text = st.text_area(
                    "Your answer",
                    value=(
                        previous_answer.answer_text or ""
                        if previous_answer
                        else ""
                    ),
                    height=180,
                    key=f"assessment_{attempt_id}_{question.id}",
                )

                answer_updates[question.id] = {
                    "selected_option_id": None,
                    "answer_text": answer_text,
                    "code": None,
                }

            elif question.type == "coding":
                code = st.text_area(
                    "Write your code here",
                    value=(
                        previous_answer.code or ""
                        if previous_answer
                        else ""
                    ),
                    height=220,
                    key=f"assessment_{attempt_id}_{question.id}",
                )

                answer_updates[question.id] = {
                    "selected_option_id": None,
                    "answer_text": None,
                    "code": code,
                }

            st.divider()

        def build_updated_answers():
            updated_answers = []

            for question in assessment.questions:
                answer_data = answer_updates[question.id]

                has_answer = any(
                    value.strip()
                    if isinstance(value, str)
                    else bool(value)
                    for value in answer_data.values()
                )

                if not has_answer:
                    continue

                updated_answers.append(
                    AssessmentAnswer(
                        question_id=question.id,
                        selected_option_id=answer_data[
                            "selected_option_id"
                        ],
                        answer_text=answer_data["answer_text"],
                        code=answer_data["code"],
                    )
                )

            return updated_answers

        submit_clicked = st.button(
            "Submit Assessment",
            key=f"submit_assessment_{attempt_id}",
            type="primary",
            use_container_width=True,
        )

        if submit_clicked:
            updated_answers = build_updated_answers()
            attempt.answers = updated_answers

            # ذخیره پاسخ‌ها پیش از ارزیابی
            run(
                backend.save_assessment_attempt(attempt)
            )

            with st.spinner("Evaluating your assessment..."):
                completed_attempt = run(
                    submit_assessment_attempt(
                        backend=backend,
                        attempt_id=attempt_id,
                        user_id=user["id"],
                    )
                )

            if completed_attempt.status == "completed":
                st.success("Your assessment has been completed.")
                st.rerun()

    except Exception as exc:
        logger.exception(
            "Failed to render or submit active assessment."
        )

        st.error(
            "An error occurred while processing the assessment."
        )

        with st.expander("Error details"):
            st.code(repr(exc))

def render_empty_state(user):
    learner = get_learner(user)
    st.markdown(f"## سلام {html_lib.escape(user['username'])}")

    if learner:
        last = learner[0]
        subject = last["subject"]
        step = last.get("next_step")
        st.caption(
            f"آخرین بار روی «{subject}» کار می‌کردیم. "
            "ادامه بدهیم یا سراغ موضوع تازه‌ای برویم؟"
        )
        suggestions = [
            {
                "text": f"ادامه‌ی «{subject}»" + (f": {step}" if step else ""),
                "icon": ":material/play_arrow:",
            },
            {
                "text": "I want to learn new subject",
                "icon": ":material/explore:",
            },
        ]
    else:
        st.caption(
            "بگو چه چیزی می‌خواهی یاد بگیری. "
            "بخش‌هایی را که از قبل بلدی بگو تا از آن‌ها رد شویم."
        )
        suggestions = [
            {
                "text": "می‌خواهم یک موضوع جدید یاد بگیرم",
                "icon": ":material/explore:",
            },
            {
                "text": "می‌خواهم بگویم چه چیزهایی را از قبل بلدم",
                "icon": ":material/fact_check:",
            },
        ]

    # گزینه‌های آزمون در هر دو حالت نمایش داده می‌شوند.
    suggestions.extend([
        {
            "text": "Placement Test",
            "icon": ":material/quiz:",
        },
        {
            "text": "Assessing the Level of Learning",
            "icon": ":material/assignment_turned_in:",
        },
    ])

    for i, item in enumerate(suggestions):
        if st.button(
            item["text"],
            icon=item["icon"],
            key=f"suggest_{i}",
            use_container_width=True,
        ):
            if item["text"] == "Placement Test":
                st.session_state.pending_assessment_purpose = "placement"
                st.rerun()

            elif item["text"] == "Assessing the Level of Learning":
                st.session_state.pending_assessment_purpose = "learning"
                st.rerun()

            else:
                st.session_state.pending_prompt = item["text"]
                st.rerun()

def render_chat(user):
    if "pending_assessment_purpose" not in st.session_state:
            st.session_state.pending_assessment_purpose = None
    
    if "assessment_setup" not in st.session_state:
        st.session_state.assessment_setup = None
        
    chat_id = st.session_state.active_chat_id
    
    # محافظ: اگر چت فعال وجود نداشت، یکی بساز
    if chat_id not in st.session_state.chats:
        ensure_active_chat(user)
        chat_id = st.session_state.active_chat_id
        
    chat = st.session_state.chats[chat_id]
    messages = get_messages(chat_id)
    
        
    st.markdown(f"### {html_lib.escape(chat['title'])}")
    if st.session_state.pending_assessment_purpose:
        render_assessment_setup(user)
        return

    if st.session_state.assessment_setup:
        render_assessment_start(user, chat_id)
        return
    
    if st.session_state.get("active_assessment_attempt_id"):
        render_active_assessment(user)
        return

    chip_prompt = st.session_state.pop("pending_prompt", None)
    if not messages and not chip_prompt:
        render_empty_state(user)

    for m in messages:
        # تعیین آواتار برای کاربر و هوش مصنوعی
        avatar = "👤" if m["role"] == "user" else "🎓"
        with st.chat_message(m["role"], avatar=avatar):
            st.markdown(m["content"])

    typed = st.chat_input("بنویس چه چیزی می‌خواهی یاد بگیری…", key=f"input_{chat_id}")
    prompt = typed or chip_prompt
    if not prompt:
        return

    first_message = chat["title"] == DEFAULT_CHAT_TITLE
    
    # نمایش پیام کاربر با آواتار
    with st.chat_message("user", avatar="👤"):
        st.markdown(prompt)
    messages.append({"role": "user", "content": prompt})

    answer = None
    # نمایش پاسخ هوش مصنوعی با آواتار
    with st.chat_message("assistant", avatar="🎓"):
        try:
            with st.spinner("Adapta در حال فکر کردن است…"):
                if first_message:
                    # بلوک جداگانه برای تولید عنوان تا در صورت خطا، پاسخ اصلی از بین نرود
                    try:
                        new_title = run(backend.generate_title(prompt))
                        run(backend.rename_chat(user["id"], chat_id, new_title))
                    except Exception:
                        logger.warning("تولید عنوان خودکار با خطا مواجه شد.")
                        fallback_title = prompt[:30] + "..."
                        run(backend.rename_chat(user["id"], chat_id, fallback_title))
                
                answer = run(backend.run_agent(user, chat_id, prompt)).strip()
            if not answer:
                answer = "پاسخی دریافت نشد. پیامت را دوباره بفرست."
            st.markdown(answer)
        except Exception as exc:
            messages.pop()  # پیام ناموفق را از نمایش حذف کن
            answer = None
            st.error("هنگام اجرای Adapta خطایی رخ داد. پیامت را دوباره بفرست.")
            with st.expander("جزئیات خطا"):
                st.code(repr(exc))

    if answer is None:
        return

    messages.append({"role": "assistant", "content": answer})
    run(backend.update_chat_activity(user["id"], chat_id))
    st.session_state.learner_dirty = True

    if first_message:
        st.session_state.chats_dirty = True
        st.rerun()

def flash(kind: str, message: str):
    """پیام موقت که بعد از st.rerun() یک بار نمایش داده می‌شود (success / error / info)."""
    st.session_state.flash = (kind, message)


def render_account_settings(user):
    # nonce: بعد از موفقیت عوض می‌شود تا فرم‌ها (به‌خصوص رمزها) خالی دوباره ساخته شوند.
    n = st.session_state.get("settings_nonce", 0)
    st.markdown("#### تنظیمات حساب")
    tab_name, tab_pass = st.tabs(["تغییر نام کاربری", "تغییر رمز عبور"])

    with tab_name:
        with st.form(f"rename_form_{n}"):
            new_name = st.text_input(
                "نام کاربری جدید", key=f"new_username_{n}",
                help="۳ تا ۲۰ کاراکتر: حرف انگلیسی، عدد و _",
            )
            submitted = st.form_submit_button("ذخیره نام کاربری", type="primary")
        if submitted:
            new_name = new_name.strip()
            if not USERNAME_RE.match(new_name):
                st.error("نام کاربری باید ۳ تا ۲۰ کاراکتر و فقط شامل حرف انگلیسی، عدد و _ باشد.")
            elif new_name.lower() == user["username"].lower():
                st.info("این همان نام کاربری فعلی توست.")
            else:
                try:
                    current = run(crud.update_profile(user["username"], "user_name", new_name))
                except ValueError:
                    st.error("این نام کاربری قبلاً گرفته شده؛ نام دیگری انتخاب کن.")
                except LookupError:
                    st.error("حساب پیدا نشد. دوباره وارد شو.")
                except Exception:
                    show_db_error()
                else:
                    # id عوض نمی‌شود؛ فقط نام نمایشی/ورود
                    st.session_state.user = {**user, "username": current}
                    st.session_state.settings_nonce = n + 1
                    flash("success", f"نام کاربری به «{current}» تغییر کرد.")
                    st.rerun()

    with tab_pass:
        with st.form(f"password_form_{n}"):
            cur_pw = st.text_input("رمز عبور فعلی", type="password", key=f"pw_cur_{n}")
            new_pw = st.text_input("رمز عبور جدید", type="password", key=f"pw_new_{n}",
                                   help="حداقل ۸ کاراکتر")
            conf_pw = st.text_input("تکرار رمز عبور جدید", type="password", key=f"pw_conf_{n}")
            submitted = st.form_submit_button("تغییر رمز عبور", type="primary")
        if submitted:
            if not cur_pw or not new_pw or not conf_pw:
                st.error("هر سه فیلد را پر کن.")
            elif len(new_pw) < 8:
                st.error("رمز عبور جدید باید حداقل ۸ کاراکتر باشد.")
            elif new_pw != conf_pw:
                st.error("تکرار رمز عبور جدید با آن یکسان نیست.")
            elif new_pw == cur_pw:
                st.error("رمز جدید باید با رمز فعلی فرق داشته باشد.")
            else:
                try:
                    valid = run(crud.verify_password(user["username"], cur_pw))
                    if valid:
                        run(crud.update_profile(user["username"], "user_pass", new_pw))
                except LookupError:
                    st.error("حساب پیدا نشد. دوباره وارد شو.")
                except Exception:
                    show_db_error()
                else:
                    if not valid:
                        st.error("رمز عبور فعلی درست نیست.")
                    else:
                        st.session_state.settings_nonce = n + 1
                        flash("success", "رمز عبور تغییر کرد.")
                        st.rerun()


def render_profile(user):
    st.markdown("### پروفایل")
    flash_msg = st.session_state.pop("flash", None)
    if flash_msg:
        getattr(st, flash_msg[0])(flash_msg[1])
    c_av, c_info = st.columns([1, 5], vertical_alignment="center")
    c_av.markdown(
        html(f'<div class="avatar">{html_lib.escape(user["username"][:1].upper())}</div>'),
        unsafe_allow_html=True,
    )
    with c_info:
        st.markdown(f"**{html_lib.escape(user['username'])}**")
        created = user.get("created_at")
        if created:
            if hasattr(created, "strftime"):
                st.caption(f"عضو از {created.strftime('%Y-%m-%d')}")
            else:
                st.caption(f"عضو از {created}")
    st.write("")
    st.markdown("#### آنچه Adapta درباره‌ی یادگیری تو می‌داند")
    learner = get_learner(user)
    if not learner:
        st.info("هنوز چیزی ثبت نشده. در گفتگو بگو چه چیزی می‌خواهی یاد بگیری و Adapta سطحت را یادداشت می‌کند.")
    for item in learner:
        with st.container(border=True):
            st.markdown(f"**{html_lib.escape(item['subject'])}** · سطح: {html_lib.escape(str(item.get('level', '—')))}")
            if item.get("known"):
                st.markdown("بلدی: " + "، ".join(item["known"]))
            if item.get("weak"):
                st.markdown("نیاز به تمرین: " + "، ".join(item["weak"]))
            if item.get("next_step"):
                st.markdown("قدم بعدی: " + item["next_step"])
            with st.popover("پاک‌کردن این موضوع", icon=":material/delete:"):
                st.caption("Adapta دیگر سطح و مباحث این موضوع را به یاد نخواهد داشت.")
                if st.button("پاک شود", key=f"reset_{item['subject']}", type="primary"):
                    run(backend.reset_learner_memory(user["id"], item["subject"]))
                    st.session_state.learner_dirty = True
                    st.rerun()

    st.divider()
    render_account_settings(user)

    st.divider()
    if st.button("خروج از حساب", icon=":material/logout:", key="profile_logout"):
        logout()


def _dashboard_value(value, default="—"):
    return value if value not in (None, "") else default


def _dashboard_percent(value):
    try:
        number = float(value)
        return f"{number:.1f}%"
    except (TypeError, ValueError):
        return "—"



def render_dashboard(user):
    import json
    import pandas as pd
    import plotly.express as px
    import plotly.graph_objects as go

    # =========================================================
    # 1. CONFIGURATION & THEME
    # =========================================================

    st.markdown("""
    <style>
    .dashboard-header {
        direction: rtl;
        text-align: right;
        padding: 8px 0 20px 0;
    }
    .dashboard-header h2 {
        font-size: 25px;
        font-weight: 800;
        margin-bottom: 5px;
    }
    .dashboard-header p {
        color: var(--text-color);
        opacity: .65;
        font-size: 13px;
        margin: 0;
    }
    .section-heading {
        direction: rtl;
        text-align: right;
        font-size: 18px;
        font-weight: 750;
        margin: 12px 0 15px 0;
    }
    .dashboard-card {
        direction: rtl;
        text-align: right;
        padding: 17px;
        border: 1px solid rgba(128,128,128,.20);
        border-radius: 13px;
        background: var(--secondary-background-color);
        min-height: 110px;
    }
    .dashboard-card-label {
        font-size: 12px;
        opacity: .7;
        margin-bottom: 12px;
    }
    .dashboard-card-value {
        font-size: 25px;
        font-weight: 800;
        line-height: 1.4;
    }
    .dashboard-card-caption {
        font-size: 11px;
        opacity: .6;
        margin-top: 5px;
    }
    .dashboard-subtitle {
        font-size: 12px;
        opacity: .65;
        margin-top: 3px;
    }
    .dashboard-question {
        direction: rtl;
        text-align: right;
        padding: 13px 15px;
        border: 1px solid rgba(128,128,128,.18);
        border-radius: 10px;
        margin-bottom: 9px;
        background: var(--secondary-background-color);
    }
    .dashboard-muted {
        font-size: 12px;
        opacity: .65;
    }
    div[data-testid="stTabs"] button {
        font-weight: 650;
    }
    div[data-testid="stMetric"] {
        direction: rtl;
        text-align: right;
    }
    </style>
    """, unsafe_allow_html=True)

    # =========================================================
    # 2. DATA ACCESS
    # =========================================================

    st.markdown("""
    <div class="dashboard-header">
        <h2>داشبورد یادگیری</h2>
        <p>نمای کلی عملکرد تحصیلی، فعالیت‌ها و مسیر پیشرفت شما</p>
    </div>
    """, unsafe_allow_html=True)

    try:
        data = run(backend.get_dashboard_data(user["id"]))
    except Exception:
        show_db_error()
        return

    attempts = data.get("attempts", []) or []
    events = data.get("events", []) or []
    chats = data.get("chats", []) or []

    completed = [
        item for item in attempts
        if item.get("status") == "completed"
        and isinstance(item.get("result"), dict)
    ]

    # =========================================================
    # 3. HELPER FUNCTIONS
    # =========================================================

    def get_score(item):
        result = item.get("result") or {}

        value = result.get(
            "score_percent",
            result.get("score", result.get("percentage"))
        )

        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    def get_questions(item):
        result = item.get("result") or {}
        return result.get("question_results") or []

    def get_correct_count(item):
        return sum(
            1 for question in get_questions(item)
            if question.get("is_correct") is True
            or question.get("correct") is True
        )

    def get_answer_stats():
        correct = 0
        incorrect = 0
        unknown = 0

        for item in completed:
            for question in get_questions(item):
                value = question.get(
                    "is_correct",
                    question.get("correct")
                )

                if value is True:
                    correct += 1
                elif value is False:
                    incorrect += 1
                else:
                    unknown += 1

        return correct, incorrect, unknown

    def format_date(value):
        if not value:
            return "—"

        if hasattr(value, "strftime"):
            return value.strftime("%Y-%m-%d %H:%M")

        return str(value)

    def get_duration_seconds(item):
        value = item.get("duration_seconds")

        try:
            if value is None:
                return None

            seconds = float(value)

            if seconds < 0:
                return None

            return seconds

        except (TypeError, ValueError):
            return None

    def format_duration(seconds):
        if seconds is None:
            return "ثبت نشده"

        total_seconds = int(round(seconds))

        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds_part = divmod(remainder, 60)

        parts = []

        if hours:
            parts.append(f"{hours} ساعت")

        if minutes:
            parts.append(f"{minutes} دقیقه")

        if seconds_part or not parts:
            parts.append(f"{seconds_part} ثانیه")

        return " و ".join(parts)

    def get_purpose(item):
        purpose = str(item.get("purpose") or "").strip()
        purpose = (
            purpose.casefold()
            .replace("-", "_")
            .replace(" ", "_")
        )

        if purpose == "placement":
            return "تعیین سطح"

        if purpose == "learning":
            return "آزمون یادگیری"

        return "سایر آزمون‌ها"

    def card(label, value, caption, icon, color):
        st.markdown(f"""
        <div class="dashboard-card">
            <div class="dashboard-card-label">
                {icon} &nbsp; {label}
            </div>
            <div class="dashboard-card-value" style="color:{color}">
                {value}
            </div>
            <div class="dashboard-card-caption">
                {caption}
            </div>
        </div>
        """, unsafe_allow_html=True)

    def section(title, subtitle=None):
        st.markdown(
            f'<div class="section-heading">{title}</div>',
            unsafe_allow_html=True
        )

        if subtitle:
            st.caption(subtitle)

    def empty_state(
        message="هنوز اطلاعات کافی برای نمایش این بخش ثبت نشده است."
    ):
        st.info(message)

    def chart_layout(fig, height=320):
        fig.update_layout(
            height=height,
            margin=dict(l=20, r=20, t=30, b=20),
            font=dict(
                family="Vazirmatn, Tahoma, sans-serif",
                size=12
            ),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            hoverlabel=dict(font_size=12),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )

        fig.update_xaxes(showgrid=False, zeroline=False)
        fig.update_yaxes(
            gridcolor="rgba(128,128,128,.15)",
            zeroline=False
        )

        return fig

    # =========================================================
    # 4. GLOBAL METRICS
    # =========================================================

    scores = [
        score
        for item in completed
        if (score := get_score(item)) is not None
    ]

    average_score = (
        sum(scores) / len(scores)
        if scores else None
    )

    subjects = {
        item.get("subject")
        for item in completed
        if item.get("subject")
    }

    correct, incorrect, unknown = get_answer_stats()
    total_questions = correct + incorrect + unknown

    # =========================================================
    # 5. DURATION METRICS
    # =========================================================

    duration_records = []

    for item in completed:
        seconds = get_duration_seconds(item)

        if seconds is None:
            continue

        duration_records.append({
            "item": item,
            "seconds": seconds,
            "purpose": get_purpose(item),
            "subject": item.get("subject") or "نامشخص",
            "title": (
                item.get("title")
                or item.get("subject")
                or "آزمون بدون عنوان"
            ),
            "date": (
                item.get("submitted_at")
                or item.get("started_at")
            ),
        })

    durations = [
        record["seconds"]
        for record in duration_records
    ]

    total_duration = sum(durations)

    average_duration = (
        total_duration / len(durations)
        if durations else None
    )

    placement_durations = [
        record["seconds"]
        for record in duration_records
        if record["purpose"] == "تعیین سطح"
    ]

    learning_durations = [
        record["seconds"]
        for record in duration_records
        if record["purpose"] == "آزمون یادگیری"
    ]

    # =========================================================
    # 6. TOP METRIC CARDS
    # =========================================================

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        card(
            "آزمون‌های تکمیل‌شده",
            str(len(completed)),
            "تعداد آزمون‌های ثبت‌شده",
            "📝",
            "#3B82F6"
        )

    with c2:
        card(
            "میانگین نمرات",
            f"{average_score:.1f}%"
            if average_score is not None else "—",
            "میانگین آزمون‌های دارای نمره",
            "📊",
            "#10B981"
        )

    with c3:
        card(
            "درس‌های ارزیابی‌شده",
            str(len(subjects)),
            "تعداد درس‌های دارای آزمون",
            "📚",
            "#A855F7"
        )

    with c4:
        card(
            "جلسات یادگیری",
            str(len(chats)),
            "تعداد جلسات ثبت‌شده",
            "💬",
            "#F59E0B"
        )

    st.markdown("<div style='height:15px'></div>",
                unsafe_allow_html=True)

    c5, c6, c7 = st.columns(3)

    with c5:
        card(
            "میانگین زمان آزمون",
            format_duration(average_duration),
            "میانگین مدت آزمون‌های دارای زمان معتبر",
            "⏱️",
            "#06B6D4"
        )

    with c6:
        card(
            "مجموع زمان آزمون‌ها",
            format_duration(total_duration),
            "مجموع زمان آزمون‌های تکمیل‌شده دارای زمان",
            "⌛",
            "#8B5CF6"
        )

    with c7:
        card(
            "آزمون‌های دارای زمان",
            str(len(duration_records)),
            f"از {len(completed)} آزمون تکمیل‌شده",
            "📈",
            "#F59E0B"
        )

    st.markdown("<div style='height:15px'></div>",
                unsafe_allow_html=True)

    # =========================================================
    # 7. TABS
    # =========================================================

    tabs = st.tabs([
        "📊 عملکرد تحصیلی",
        "🎯 نمرات و پاسخ‌ها",
        "💡 نقاط قوت و ضعف",
        "📝 تحلیل آزمون‌ها",
        "💬 جلسات یادگیری",
        "🧭 مسیر یادگیری"
    ])

    # =========================================================
    # TAB 1 - ACADEMIC PERFORMANCE
    # =========================================================

    with tabs[0]:

        section(
            "تقویم فعالیت‌های یادگیری",
            "روزهایی که در آن‌ها فعالیت آموزشی ثبت شده مشخص هستند؛ برای دیدن جزئیات، روی روز موردنظر کلیک کنید."
        )

        import calendar
        from datetime import date, datetime

        # گردآوری فعالیت‌ها از آزمون‌ها، جلسات گفت‌وگو و رویدادهای یادگیری
        activity_records = []

        def add_activity(record, activity_type, date_fields, title_fields, detail_fields):
            if not isinstance(record, dict):
                return

            raw_date = next(
                (record.get(field) for field in date_fields if record.get(field)),
                None
            )
            if raw_date is None:
                return

            parsed_date = pd.to_datetime(raw_date, errors="coerce", utc=True)
            if pd.isna(parsed_date):
                return

            activity_title = next(
                (record.get(field) for field in title_fields if record.get(field)),
                None
            ) or activity_type

            activity_detail = next(
                (record.get(field) for field in detail_fields if record.get(field)),
                None
            )

            activity_records.append({
                "date": parsed_date.date(),
                "type": activity_type,
                "title": str(activity_title),
                "detail": str(activity_detail) if activity_detail else "",
                "raw": record,
            })

        for attempt in attempts:
            add_activity(
                attempt,
                "آزمون",
                ("submitted_at", "completed_at", "started_at", "created_at"),
                ("title", "subject", "name"),
                ("status", "score", "score_percent")
            )

        for chat in chats:
            add_activity(
                chat,
                "جلسه یادگیری",
                ("updated_at", "last_message_at", "created_at", "started_at"),
                ("title", "subject", "name"),
                ("summary", "description")
            )

        for event in events:
            add_activity(
                event,
                "رویداد آموزشی",
                ("created_at", "occurred_at", "timestamp", "event_time", "updated_at"),
                ("topic", "subject", "kind", "title"),
                ("description", "kind", "topic")
            )

        if not activity_records:
            empty_state("هنوز فعالیتی با تاریخ معتبر برای نمایش در تقویم ثبت نشده است.")
        else:
            activity_by_date = {}
            for activity in activity_records:
                activity_by_date.setdefault(activity["date"], []).append(activity)

            today = date.today()
            month_state_key = f"academic_calendar_month_{user['id']}"
            selected_state_key = f"academic_calendar_selected_{user['id']}"

            if selected_state_key not in st.session_state:
                st.session_state[selected_state_key] = (
                    today if today in activity_by_date else max(activity_by_date)
                )

            initial_selected_date = st.session_state[selected_state_key]
            if month_state_key not in st.session_state:
                st.session_state[month_state_key] = (
                    initial_selected_date.year,
                    initial_selected_date.month
                )

            current_year, current_month = st.session_state[month_state_key]

            nav_prev, nav_title, nav_next = st.columns([1, 4, 1])

            with nav_prev:
                if st.button("ماه قبل", key=f"academic_prev_{user['id']}", use_container_width=True):
                    if current_month == 1:
                        target_month = (current_year - 1, 12)
                    else:
                        target_month = (current_year, current_month - 1)
                    st.session_state[month_state_key] = target_month
                    st.session_state[selected_state_key] = None
                    st.rerun()

            with nav_title:
                month_names = [
                    "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
                    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر"
                ]
                st.markdown(
                    f"<div style='text-align:center;font-size:18px;font-weight:750;padding:7px 0'>"
                    f"{month_names[current_month - 1]} {current_year}</div>",
                    unsafe_allow_html=True
                )

            with nav_next:
                if st.button("ماه بعد", key=f"academic_next_{user['id']}", use_container_width=True):
                    if current_month == 12:
                        target_month = (current_year + 1, 1)
                    else:
                        target_month = (current_year, current_month + 1)
                    st.session_state[month_state_key] = target_month
                    st.session_state[selected_state_key] = None
                    st.rerun()

            st.caption("تقویم بر اساس تاریخ میلادی داده‌های ذخیره‌شده نمایش داده می‌شود. نقطه سبز نشان‌دهنده وجود فعالیت در آن روز است.")

            weekday_names = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
            weekday_cols = st.columns(7)
            for col, weekday in zip(weekday_cols, weekday_names):
                col.markdown(
                    f"<div style='text-align:center;font-weight:700;padding:5px 0'>{weekday}</div>",
                    unsafe_allow_html=True
                )

            cal = calendar.Calendar(firstweekday=5)  # Saturday
            weeks = cal.monthdayscalendar(current_year, current_month)

            for week_index, week in enumerate(weeks):
                day_cols = st.columns(7)
                for col, day_number in zip(day_cols, week):
                    with col:
                        if day_number == 0:
                            st.markdown("<div style='height:38px'></div>", unsafe_allow_html=True)
                            continue

                        this_date = date(current_year, current_month, day_number)
                        has_activity = this_date in activity_by_date
                        is_selected = st.session_state[selected_state_key] == this_date
                        label = f"● {day_number}" if has_activity else str(day_number)

                        if st.button(
                            label,
                            key=f"academic_day_{user['id']}_{current_year}_{current_month}_{day_number}",
                            type="primary" if is_selected else ("secondary" if has_activity else "tertiary"),
                            use_container_width=True
                        ):
                            st.session_state[selected_state_key] = this_date
                            st.rerun()

            selected_date = st.session_state[selected_state_key]
            selected_activities = activity_by_date.get(selected_date, []) if selected_date else []

            st.divider()
            if selected_date:
                section(
                    f"جزئیات فعالیت‌های روز {selected_date.strftime('%Y-%m-%d')}",
                    f"{len(selected_activities)} فعالیت ثبت‌شده"
                )
            else:
                section("جزئیات فعالیت روزانه", "برای مشاهده گزارش، یکی از روزهای تقویم را انتخاب کنید.")

            if not selected_activities:
                st.info("برای این روز فعالیتی ثبت نشده است. روزهای دارای نقطه در تقویم، فعالیت ثبت‌شده دارند.")
            else:
                for activity_index, activity in enumerate(selected_activities, 1):
                    with st.container(border=True):
                        st.markdown(f"**{activity_index}. {activity['type']} — {activity['title']}**")
                        if activity["detail"]:
                            st.caption(activity["detail"])

                        raw = activity["raw"]
                        if activity["type"] == "آزمون":
                            score = get_score(raw)
                            if score is not None:
                                st.metric("نمره آزمون", f"{score:.1f}%")
                            st.caption(f"وضعیت: {raw.get('status') or 'ثبت‌نشده'}")
                        elif activity["type"] == "جلسه یادگیری":
                            thread_id = raw.get("thread_id")
                            if thread_id:
                                st.caption(f"شناسه جلسه: {thread_id}")
                            if raw.get("created_at"):
                                st.caption(f"زمان ایجاد: {format_date(raw.get('created_at'))}")
                        else:
                            if raw.get("kind"):
                                st.caption(f"نوع رویداد: {raw.get('kind')}")
                            if raw.get("subject"):
                                st.caption(f"درس: {raw.get('subject')}")
                            if raw.get("topic"):
                                st.caption(f"موضوع: {raw.get('topic')}")

        st.divider()

        section(
            "ترکیب آزمون‌های انجام‌شده",
            "توزیع آزمون‌ها بر اساس هدف ارزیابی"
        )

        purpose_counts = {
            "تعیین سطح": 0,
            "آزمون یادگیری": 0,
            "سایر آزمون‌ها": 0,
        }

        for item in completed:
            purpose_counts[get_purpose(item)] += 1

        purpose_df = pd.DataFrame([
            {"نوع آزمون": name, "تعداد": count}
            for name, count in purpose_counts.items()
            if count > 0
        ])

        if purpose_df.empty:
            empty_state(
                "اطلاعاتی برای نمایش ترکیب آزمون‌ها ثبت نشده است."
            )
        else:
            purpose_total = int(purpose_df["تعداد"].sum())

            fig = go.Figure(
                data=[
                    go.Pie(
                        labels=purpose_df["نوع آزمون"],
                        values=purpose_df["تعداد"],
                        hole=0.58,
                        sort=False,
                        textinfo="percent",
                        textposition="inside",
                        hovertemplate=(
                            "%{label}<br>"
                            "تعداد: %{value}<br>"
                            "سهم: %{percent}"
                            "<extra></extra>"
                        ),
                    )
                ]
            )

            fig.update_layout(
                height=350,
                showlegend=True,
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=-0.12,
                    xanchor="center",
                    x=0.5,
                ),
                margin=dict(l=20, r=20, t=25, b=55),
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Vazirmatn, Tahoma", size=12),
                annotations=[
                    dict(
                        text=(
                            f"<b>{purpose_total}</b>"
                            "<br><span style='font-size:11px'>آزمون</span>"
                        ),
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font=dict(size=19),
                    )
                ],
            )

            st.plotly_chart(
                fig,
                use_container_width=True,
                key="assessment_purpose_distribution",
            )

        # -----------------------------------------------------
        # ASSESSMENT DURATION ANALYSIS
        # -----------------------------------------------------

        st.divider()

        section(
            "تحلیل زمان آزمون‌ها",
            "مقایسه مدت زمانی که برای تکمیل آزمون‌ها صرف شده است"
        )

        if not duration_records:
            empty_state(
                "برای آزمون‌های تکمیل‌شده، اطلاعات زمانی معتبری ثبت نشده است."
            )
        else:
            time_col1, time_col2, time_col3 = st.columns(3)

            time_col1.metric(
                "کل زمان آزمون‌ها",
                format_duration(total_duration)
            )

            time_col2.metric(
                "میانگین زمان هر آزمون",
                format_duration(average_duration)
            )

            time_col3.metric(
                "طولانی‌ترین آزمون",
                format_duration(max(durations))
            )

            st.markdown("#### مقایسه مدت آزمون‌ها")

            duration_df = pd.DataFrame([
                {
                    "عنوان آزمون": record["title"],
                    "مدت (دقیقه)": round(
                        record["seconds"] / 60, 2
                    ),
                    "نوع آزمون": record["purpose"],
                    "درس": record["subject"],
                    "تاریخ": format_date(record["date"]),
                }
                for record in duration_records
            ])

            fig = px.bar(
                duration_df,
                x="عنوان آزمون",
                y="مدت (دقیقه)",
                color="نوع آزمون",
                hover_data=["درس", "تاریخ"],
                barmode="group",
            )

            fig.update_layout(
                xaxis_title="آزمون",
                yaxis_title="مدت (دقیقه)",
            )

            fig.update_traces(
                hovertemplate=(
                    "%{x}<br>"
                    "مدت: %{y:.2f} دقیقه"
                    "<extra></extra>"
                )
            )

            st.plotly_chart(
                chart_layout(fig, 380),
                use_container_width=True,
                key="assessment_duration_chart",
            )

            st.markdown("#### مجموع زمان بر اساس نوع آزمون")

            purpose_duration = []

            for purpose_name, values in [
                ("تعیین سطح", placement_durations),
                ("آزمون یادگیری", learning_durations),
            ]:
                if values:
                    purpose_duration.append({
                        "نوع آزمون": purpose_name,
                        "مجموع زمان (دقیقه)": round(
                            sum(values) / 60, 2
                        ),
                    })

            if purpose_duration:
                purpose_time_df = pd.DataFrame(
                    purpose_duration
                )

                fig = px.bar(
                    purpose_time_df,
                    x="نوع آزمون",
                    y="مجموع زمان (دقیقه)",
                    text_auto=".1f",
                )

                fig.update_traces(textposition="outside")

                st.plotly_chart(
                    chart_layout(fig, 300),
                    use_container_width=True,
                    key="assessment_duration_by_purpose",
                )

        # -----------------------------------------------------
        # ASSESSMENT HISTORY
        # -----------------------------------------------------

        st.divider()

        section("سوابق آزمون")

        if not completed:
            empty_state(
                "هنوز آزمون تکمیل‌شده‌ای برای نمایش سوابق وجود ندارد."
            )
        else:
            for index, item in enumerate(completed, 1):

                score = get_score(item)

                title = (
                    item.get("title")
                    or item.get("subject")
                    or f"آزمون {index}"
                )

                date_label = format_date(
                    item.get("submitted_at")
                    or item.get("started_at")
                )

                duration_label = format_duration(
                    get_duration_seconds(item)
                )

                with st.expander(
                    f"📝 {title} | {date_label} | "
                    f"مدت: {duration_label} | "
                    f"نمره: {_dashboard_percent(score)}",
                    expanded=False,
                ):
                    c1, c2, c3, c4 = st.columns(4)

                    c1.metric(
                        "درس",
                        item.get("subject") or "نامشخص"
                    )

                    c2.metric(
                        "موضوع",
                        item.get("topic") or "نامشخص"
                    )

                    c3.metric(
                        "نمره",
                        _dashboard_percent(score)
                    )

                    c4.metric(
                        "مدت آزمون",
                        duration_label
                    )

                    st.caption(f"تاریخ ثبت: {date_label}")

                    st.caption(
                        f"نوع ارزیابی: {get_purpose(item)}"
                    )

    # =========================================================
    # TAB 2 - SCORES & ANSWERS
    # =========================================================

    with tabs[1]:

        # -----------------------------------------------------
        # ANSWER ANALYSIS BY SUBJECT
        # -----------------------------------------------------

        section(
            "تحلیل پاسخ‌های آزمون",
            "تجمیع پاسخ‌های صحیح و نادرست تمام تلاش‌های آزمون، به تفکیک درس"
        )

        # ساختار داده:
        # assessment_attempts.result -> question_results -> is_correct
        # نام درس از subject که از اتصال assessment_attempts به assessments
        # در backend.get_dashboard_data برگردانده می‌شود، خوانده می‌شود.
        subject_answer_stats = {}

        for attempt in completed:
            subject_name = str(
                attempt.get("subject") or "درس نامشخص"
            ).strip() or "درس نامشخص"

            stats = subject_answer_stats.setdefault(
                subject_name,
                {"صحیح": 0, "نادرست": 0, "نامشخص": 0}
            )

            result_data = attempt.get("result") or {}
            question_results = result_data.get("question_results") or []

            if isinstance(question_results, dict):
                question_results = list(question_results.values())

            if not isinstance(question_results, list):
                continue

            for question_result in question_results:
                if not isinstance(question_result, dict):
                    stats["نامشخص"] += 1
                    continue

                # is_correct در JSON نتیجه ارزیابی، مقدار مرجع است.
                # از "or" استفاده نمی‌کنیم؛ چون False یک مقدار معتبر است.
                is_correct = question_result.get("is_correct")

                if is_correct is True:
                    stats["صحیح"] += 1
                elif is_correct is False:
                    stats["نادرست"] += 1
                else:
                    stats["نامشخص"] += 1

        if subject_answer_stats:
            answer_rows = [
                {
                    "درس": subject,
                    "پاسخ صحیح": values["صحیح"],
                    "پاسخ نادرست": values["نادرست"],
                    "نامشخص": values["نامشخص"],
                    "مجموع پاسخ‌های مشخص": values["صحیح"] + values["نادرست"],
                }
                for subject, values in subject_answer_stats.items()
            ]

            answer_df = pd.DataFrame(answer_rows).sort_values(
                "درس"
            ).reset_index(drop=True)

            # نمودار میله‌ای گروهی؛ هر درس فقط یک‌بار نمایش داده می‌شود.
            fig = go.Figure()

            fig.add_trace(
                go.Bar(
                    name="پاسخ صحیح",
                    x=answer_df["درس"],
                    y=answer_df["پاسخ صحیح"],
                    text=answer_df["پاسخ صحیح"],
                    textposition="outside",
                    marker_color="#10B981",
                    hovertemplate=(
                        "درس: %{x}<br>"
                        "پاسخ صحیح: %{y}"
                        "<extra></extra>"
                    ),
                )
            )

            fig.add_trace(
                go.Bar(
                    name="پاسخ نادرست",
                    x=answer_df["درس"],
                    y=answer_df["پاسخ نادرست"],
                    text=answer_df["پاسخ نادرست"],
                    textposition="outside",
                    marker_color="#EF4444",
                    hovertemplate=(
                        "درس: %{x}<br>"
                        "پاسخ نادرست: %{y}"
                        "<extra></extra>"
                    ),
                )
            )

            fig.update_layout(
                barmode="group",
                height=390,
                margin=dict(l=15, r=15, t=25, b=80),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Tahoma"),
                xaxis_title="درس",
                yaxis_title="تعداد پاسخ‌ها",
                legend_title_text="وضعیت پاسخ",
            )
            fig.update_xaxes(tickangle=-25)
            fig.update_yaxes(rangemode="tozero", dtick=1)

            st.plotly_chart(
                fig,
                use_container_width=True,
                key="answer_status_by_subject",
            )

            unknown_total = int(answer_df["نامشخص"].sum())
            if unknown_total:
                st.info(
                    f"تعداد پاسخ‌هایی که وضعیت صحیح یا نادرست آن‌ها مشخص نیست: "
                    f"{unknown_total}. این پاسخ‌ها در دو ستون نمودار محاسبه نشده‌اند."
                )

            st.dataframe(
                answer_df,
                use_container_width=True,
                hide_index=True,
            )
        else:
            empty_state(
                "اطلاعات پاسخ‌های آزمون در نتایج آزمون‌های تکمیل‌شده در دسترس نیست."
            )

        st.divider()

        # -----------------------------------------------------
        # AVERAGE SCORE BY SUBJECT
        # -----------------------------------------------------

        section(
            "مقایسه نمرات آزمون‌ها",
            "میانگین نمره آزمون‌های تکمیل‌شده برای هر درس"
        )

        subject_scores = []

        for item in completed:
            score = get_score(item)

            if score is not None:
                subject_scores.append({
                    "درس": item.get("subject") or "درس نامشخص",
                    "نمره": score,
                    "آزمون": item.get("title") or "بدون عنوان"
                })

        if subject_scores:
            df = pd.DataFrame(subject_scores)

            average_by_subject = (
                df.groupby("درس", as_index=False)
                .agg(
                    **{
                        "میانگین نمره": ("نمره", "mean"),
                        "تعداد آزمون": ("نمره", "count"),
                    }
                )
            )
            average_by_subject["میانگین نمره"] = (
                average_by_subject["میانگین نمره"].round(1)
            )

            fig = px.bar(
                average_by_subject,
                x="درس",
                y="میانگین نمره",
                text="میانگین نمره",
                hover_data=["تعداد آزمون"],
                labels={
                    "درس": "درس",
                    "میانگین نمره": "میانگین نمره (درصد)",
                    "تعداد آزمون": "تعداد آزمون‌های ثبت‌شده",
                },
            )

            fig.update_traces(
                textposition="outside",
                cliponaxis=False,
            )
            fig.update_layout(
                showlegend=False,
                yaxis_title="میانگین نمره (درصد)",
                xaxis_title="درس",
            )
            fig.update_yaxes(rangemode="tozero")

            st.plotly_chart(
                chart_layout(fig, 360),
                use_container_width=True,
                key="average_exam_score_by_subject",
            )

            st.dataframe(
                average_by_subject.rename(
                    columns={
                        "میانگین نمره": "میانگین نمره (%)",
                        "تعداد آزمون": "تعداد آزمون‌ها",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            empty_state("هنوز نمره معتبری برای محاسبه میانگین درس‌ها ثبت نشده است.")

    # =========================================================
    # TAB 3 - STRENGTHS & WEAKNESSES
    # =========================================================

    with tabs[2]:

        section(
            "نقاط قوت و زمینه‌های نیازمند تمرین",
            "تحلیل‌هایی که در نتایج آزمون‌ها ثبت شده‌اند"
        )

        strength_count = 0
        weakness_count = 0

        for item in completed:
            result = item.get("result") or {}

            strength_count += len(result.get("strengths") or [])
            weakness_count += len(result.get("weaknesses") or [])

        c1, c2 = st.columns(2)

        c1.metric(
            "موارد ثبت‌شده به‌عنوان نقطه قوت",
            strength_count
        )

        c2.metric(
            "موارد نیازمند تمرین",
            weakness_count
        )

        st.divider()

        if not strength_count and not weakness_count:
            empty_state(
                "هنوز تحلیل نقاط قوت و ضعف در نتایج آزمون‌ها ثبت نشده است."
            )
        else:
            for item in completed:
                result = item.get("result") or {}

                strengths = result.get("strengths") or []
                weaknesses = result.get("weaknesses") or []

                if not strengths and not weaknesses:
                    continue

                with st.container(border=True):
                    st.markdown(
                        f"### {item.get('subject') or 'درس نامشخص'}"
                    )

                    st.caption(
                        item.get("topic") or "موضوع نامشخص"
                    )

                    left, right = st.columns(2)

                    with left:
                        st.markdown("#### 🟢 نقاط قوت")

                        if strengths:
                            for value in strengths:
                                st.success(str(value))
                        else:
                            st.caption("موردی ثبت نشده است.")

                    with right:
                        st.markdown("#### 🟠 نیازمند تمرین")

                        if weaknesses:
                            for value in weaknesses:
                                st.warning(str(value))
                        else:
                            st.caption("موردی ثبت نشده است.")

    # =========================================================
    # TAB 4 - QUESTION ANALYSIS
    # =========================================================

    with tabs[3]:

        # -----------------------------------------------------
        # ASSESSMENT APPROACH / DIFFICULTY DISTRIBUTION
        # -----------------------------------------------------

        section(
            "توزیع سطح آزمون‌ها",
            "تعداد آزمون‌های ساده، متوسط و سخت؛ بر اساس رویکرد ثبت‌شده در تعریف هر آزمون"
        )

        approach_labels = {
            "practical": "ساده",
            "balanced": "متوسط",
            "conceptual": "متوسط",
            "challenging": "سخت",
        }

        difficulty_order = ["ساده", "متوسط", "سخت"]
        overall_difficulty = {label: 0 for label in difficulty_order}
        subject_difficulty = {}
        unclassified_approaches = {}

        for attempt in completed:
            definition = attempt.get("definition") or {}

            # در صورت ذخیره‌شدن JSON به شکل رشته، آن را به دیکشنری تبدیل می‌کنیم.
            if isinstance(definition, str):
                try:
                    definition = json.loads(definition)
                except (TypeError, ValueError):
                    definition = {}

            if not isinstance(definition, dict):
                definition = {}

            approach = str(definition.get("approach") or "").strip().lower()
            difficulty = approach_labels.get(approach)

            if difficulty is None:
                unclassified_approaches[approach or "ثبت‌نشده"] = (
                    unclassified_approaches.get(approach or "ثبت‌نشده", 0) + 1
                )
                continue

            subject_name = attempt.get("subject") or "درس نامشخص"
            overall_difficulty[difficulty] += 1

            subject_counts = subject_difficulty.setdefault(
                subject_name,
                {label: 0 for label in difficulty_order}
            )
            subject_counts[difficulty] += 1

        total_classified = sum(overall_difficulty.values())

        if total_classified == 0:
            empty_state(
                "برای آزمون‌های تکمیل‌شده، مقدار approach در ستون definition ثبت نشده یا قابل شناسایی نیست."
            )
        else:
            difficulty_df = pd.DataFrame([
                {"سطح آزمون": label, "تعداد": overall_difficulty[label]}
                for label in difficulty_order
            ])

            pie_col, summary_col = st.columns([1.5, 1])

            with pie_col:
                fig = go.Figure(
                    data=[
                        go.Pie(
                            labels=difficulty_df["سطح آزمون"],
                            values=difficulty_df["تعداد"],
                            hole=0.55,
                            sort=False,
                            textinfo="label+percent",
                            hovertemplate=(
                                "%{label}<br>"
                                "تعداد آزمون: %{value}<br>"
                                "سهم: %{percent}"
                                "<extra></extra>"
                            ),
                        )
                    ]
                )
                fig.update_layout(
                    height=350,
                    margin=dict(l=15, r=15, t=25, b=25),
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(family="Vazirmatn, Tahoma", size=12),
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=-0.08,
                                xanchor="center", x=0.5),
                    annotations=[
                        dict(
                            text=f"<b>{total_classified}</b><br><span style='font-size:11px'>آزمون</span>",
                            x=0.5, y=0.5, showarrow=False,
                            font=dict(size=19),
                        )
                    ],
                )
                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    key="overall_assessment_difficulty_pie",
                )

            with summary_col:
                st.markdown("#### خلاصه آزمون‌ها")
                for label in difficulty_order:
                    count = overall_difficulty[label]
                    percentage = count / total_classified * 100
                    st.metric(label, count, f"{percentage:.1f}٪ از آزمون‌های طبقه‌بندی‌شده")
                st.caption(f"مجموع آزمون‌های طبقه‌بندی‌شده: {total_classified}")

            st.divider()

            section(
                "سطح آزمون‌ها به تفکیک درس",
                "مقایسه تعداد آزمون‌های ساده، متوسط و سخت در هر درس"
            )

            if subject_difficulty:
                subject_difficulty_df = pd.DataFrame([
                    {
                        "درس": subject,
                        "ساده": counts["ساده"],
                        "متوسط": counts["متوسط"],
                        "سخت": counts["سخت"],
                    }
                    for subject, counts in subject_difficulty.items()
                ])

                fig = go.Figure()
                for label in difficulty_order:
                    fig.add_trace(
                        go.Bar(
                            name=label,
                            x=subject_difficulty_df["درس"],
                            y=subject_difficulty_df[label],
                            text=subject_difficulty_df[label],
                            textposition="outside",
                            hovertemplate=(
                                "درس: %{x}<br>"
                                f"سطح: {label}<br>"
                                "تعداد آزمون: %{y}"
                                "<extra></extra>"
                            ),
                        )
                    )

                fig.update_layout(
                    barmode="group",
                    height=400,
                    margin=dict(l=15, r=15, t=25, b=75),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(family="Vazirmatn, Tahoma", size=12),
                    xaxis_title="درس",
                    yaxis_title="تعداد آزمون‌ها",
                    legend_title_text="سطح آزمون",
                )
                fig.update_xaxes(tickangle=-25, showgrid=False)
                fig.update_yaxes(rangemode="tozero", dtick=1,
                                 gridcolor="rgba(128,128,128,.15)")

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    key="assessment_difficulty_by_subject",
                )
            else:
                empty_state("برای درس‌ها، سطح آزمون قابل طبقه‌بندی ثبت نشده است.")

        if unclassified_approaches:
            unknown_total = sum(unclassified_approaches.values())
            st.info(
                f"{unknown_total} آزمون به دلیل مقدار نامشخص یا پشتیبانی‌نشده در approach "
                "در نمودارها محاسبه نشده است. "
                f"جزئیات مقادیر: {unclassified_approaches}"
            )

        st.divider()

        # -----------------------------------------------------
        # DETAILED QUESTION ANALYSIS
        # -----------------------------------------------------

        section(
            "تحلیل جزئی پاسخ‌ها",
            "برای مشاهده جزئیات هر سؤال، ابتدا آزمون و سپس سؤال موردنظر را باز کنید."
        )

        if not completed:
            empty_state()
        else:
            for item_index, item in enumerate(completed, 1):

                result = item.get("result") or {}
                questions = result.get("question_results") or []

                exam_title = (
                    item.get("title")
                    or item.get("subject")
                    or f"آزمون {item_index}"
                )
                exam_topic = item.get("topic") or "موضوع نامشخص"

                # هر آزمون در ابتدا بسته است.
                with st.expander(
                    f"📚 {exam_title} — {exam_topic}",
                    expanded=False
                ):

                    if not questions:
                        st.info(
                            "جزئیات سؤال‌های این آزمون ثبت نشده است."
                        )
                        continue

                    definition = item.get("definition") or {}
                    definition_questions = definition.get("questions") or []

                    question_defs = {
                        str(q.get("id")): q
                        for q in definition_questions
                        if isinstance(q, dict) and q.get("id") is not None
                    }

                    submitted_answers = item.get("answers") or []
                    answer_by_question = {
                        str(answer.get("question_id")): answer
                        for answer in submitted_answers
                        if isinstance(answer, dict)
                        and answer.get("question_id") is not None
                    }

                    correct_count = sum(
                        1 for q in questions
                        if q.get("is_correct", q.get("correct")) is True
                    )
                    st.caption(
                        f"تعداد سؤال‌ها: {len(questions)}  |  "
                        f"پاسخ صحیح: {correct_count}  |  "
                        f"پاسخ نادرست: "
                        f"{sum(1 for q in questions if q.get('is_correct', q.get('correct')) is False)}"
                    )
                    st.divider()

                    # هر سؤال یک آکاردئون مستقل و در ابتدا بسته است.
                    for question_index, question in enumerate(questions, 1):

                        question_id = question.get("question_id")
                        qdef = question_defs.get(str(question_id), {})

                        prompt = (
                            question.get("question")
                            or question.get("question_text")
                            or qdef.get("prompt")
                            or f"سؤال {question_index}"
                        )

                        status = question.get(
                            "is_correct",
                            question.get("correct")
                        )

                        if status is True:
                            status_label = "✅ صحیح"
                        elif status is False:
                            status_label = "❌ نادرست"
                        else:
                            status_label = "⚪ نامشخص"

                        answer = answer_by_question.get(
                            str(question_id), {}
                        )

                        submitted_text = (
                            answer.get("answer_text")
                            or answer.get("code")
                            or question.get("user_answer")
                            or question.get("submitted_answer")
                        )

                        options = qdef.get("options") or question.get("options") or []

                        selected_option_id = (
                            answer.get("selected_option_id")
                            or question.get("selected_option_id")
                        )

                        if not submitted_text and selected_option_id is not None:
                            selected_option = next(
                                (
                                    option for option in options
                                    if isinstance(option, dict)
                                    and str(option.get("id")) == str(selected_option_id)
                                ),
                                None
                            )
                            if selected_option:
                                submitted_text = selected_option.get("text") or selected_option.get("label")

                        if submitted_text is None or submitted_text == "":
                            submitted_text = "پاسخی ثبت نشده است."

                        # پاسخ صحیح ممکن است در نتیجه ارزیابی یا تعریف سؤال ذخیره شده باشد.
                        correct_text = (
                            question.get("correct_answer")
                            or question.get("expected_answer")
                            or question.get("answer_key")
                            or qdef.get("correct_answer")
                            or qdef.get("expected_answer")
                            or qdef.get("answer_key")
                        )

                        correct_option_id = (
                            question.get("correct_option_id")
                            or qdef.get("correct_option_id")
                        )

                        if correct_text is None and options:
                            correct_option = next(
                                (
                                    option for option in options
                                    if isinstance(option, dict)
                                    and (
                                        option.get("is_correct") is True
                                        or option.get("correct") is True
                                        or (
                                            correct_option_id is not None
                                            and str(option.get("id")) == str(correct_option_id)
                                        )
                                    )
                                ),
                                None
                            )
                            if correct_option:
                                correct_text = (
                                    correct_option.get("text")
                                    or correct_option.get("label")
                                )

                        explanation = (
                            question.get("explanation")
                            or question.get("feedback")
                            or question.get("evaluation_feedback")
                            or qdef.get("explanation")
                            or qdef.get("feedback")
                        )

                        # عنوان سؤال؛ با کلیک باز و با کلیک مجدد بسته می‌شود.
                        with st.expander(
                            f"سؤال {question_index} | {status_label} | "
                            f"{str(prompt).replace(chr(10), ' ')[:100]}",
                            expanded=False
                        ):
                            st.markdown("#### متن سؤال")
                            st.write(prompt)

                            st.divider()
                            st.markdown("#### پاسخ ثبت‌شده شما")
                            if status is True:
                                st.success(str(submitted_text))
                            elif status is False:
                                st.error(str(submitted_text))
                            else:
                                st.info(str(submitted_text))

                            st.divider()
                            st.markdown("#### پاسخ صحیح")
                            if correct_text is not None:
                                st.success(str(correct_text))
                            else:
                                st.warning(
                                    "پاسخ صحیح جداگانه در داده‌های این سؤال ذخیره نشده است."
                                )

                            st.divider()
                            st.markdown("#### توضیح پاسخ و بازخورد ارزیابی")
                            if explanation:
                                st.info(str(explanation))
                            else:
                                st.caption(
                                    "توضیح یا بازخوردی برای این سؤال ثبت نشده است."
                                )

    # =========================================================
    # TAB 5 - LEARNING SESSIONS
    # =========================================================

    with tabs[4]:

        section(
            "فعالیت در جلسات یادگیری",
            "گزارش جلسات گفت‌وگو و رویدادهای آموزشی"
        )

        if not chats:
            empty_state("هنوز جلسه یادگیری ثبت نشده است.")
        else:
            event_counts = {}

            for event in events:
                key = str(event.get("thread_id") or "")
                event_counts[key] = event_counts.get(key, 0) + 1

            c1, c2 = st.columns(2)

            c1.metric("تعداد جلسات", len(chats))
            c2.metric("رویدادهای یادگیری", len(events))

            st.divider()
            section("فهرست جلسات")

            for chat in chats:
                thread_id = str(chat.get("thread_id") or "")
                count = event_counts.get(thread_id, 0)

                with st.container(border=True):
                    st.markdown(
                        f"**💬 {chat.get('title') or 'گفتگوی جدید'}**"
                    )

                    a, b = st.columns(2)

                    a.caption(
                        f"آخرین فعالیت: "
                        f"{format_date(chat.get('updated_at'))}"
                    )

                    b.caption(f"رویدادهای یادگیری: {count}")

                    st.progress(
                        min(count / 10, 1.0),
                        text=f"{count} رویداد ثبت‌شده"
                    )

            if not events:
                st.caption(
                    "برای این جلسات رویداد یادگیری ثبت نشده است."
                )

    # =========================================================
    # TAB 6 - LEARNING JOURNEY
    # =========================================================

    with tabs[5]:

        section(
            "مسیر یادگیری",
            "تاریخچه رویدادهای آموزشی و تغییرات ثبت‌شده"
        )

        if not events:
            empty_state(
                "هنوز رویدادی در مسیر یادگیری ثبت نشده است."
            )
        else:
            c1, c2 = st.columns(2)

            c1.metric("کل رویدادهای یادگیری", len(events))

            subjects_with_events = {
                event.get("subject")
                for event in events
                if event.get("subject")
            }

            c2.metric("درس‌های فعال", len(subjects_with_events))

            st.divider()

            event_types = {}

            for event in events:
                kind = event.get("kind") or "نامشخص"
                event_types[kind] = event_types.get(kind, 0) + 1

            section("توزیع انواع رویدادها")

            event_df = pd.DataFrame([
                {"نوع رویداد": key, "تعداد": value}
                for key, value in event_types.items()
            ])

            fig = px.bar(
                event_df,
                x="نوع رویداد",
                y="تعداد",
                text="تعداد"
            )

            fig.update_traces(textposition="outside")

            st.plotly_chart(
                chart_layout(fig, 300),
                use_container_width=True
            )

            st.divider()
            section("تاریخچه یادگیری")

            grouped = {}

            for event in events:
                subject = (
                    event.get("subject")
                    or "موضوع نامشخص"
                )

                grouped.setdefault(subject, []).append(event)

            for subject, rows in grouped.items():
                with st.expander(
                    f"📚 {subject} — {len(rows)} رویداد",
                    expanded=True
                ):
                    for event in rows:
                        topic = (
                            event.get("topic")
                            or "بدون موضوع مشخص"
                        )

                        kind = event.get("kind") or "رویداد"
                        details = []

                        if event.get("correct") is not None:
                            details.append(
                                "پاسخ صحیح"
                                if event["correct"]
                                else "پاسخ نادرست"
                            )

                        if event.get("difficulty"):
                            details.append(
                                f"دشواری: {event['difficulty']}"
                            )

                        if event.get("mastery_after") is not None:
                            details.append(
                                f"Mastery ثبت‌شده: "
                                f"{event['mastery_after']}"
                            )

                        detail_text = (
                            " · ".join(details)
                            if details
                            else "جزئیات اضافی ثبت نشده"
                        )

                        st.markdown(
                            f"""
                            <div class="dashboard-question">
                                <strong>{topic}</strong>
                                <div class="dashboard-subtitle">
                                    {kind} · {format_date(event.get('created_at'))}
                                </div>
                                <div class="dashboard-subtitle">
                                    {detail_text}
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

            st.caption(
                "این گزارش رویدادهای ثبت‌شده را نمایش می‌دهد. "
                "تعداد رویدادها به‌تنهایی معیار تسلط نیست."
            )

    # =========================================================
    # 8. FOOTER
    # =========================================================

    st.divider()

    left, right = st.columns([3, 1])

    with left:
        st.caption("Adapta · Learning Analytics Dashboard")

    with right:
        if st.button(
            "بازگشت به گفتگو",
            icon=":material/arrow_back:",
            key="dash_back",
            use_container_width=True
        ):
            st.session_state.view = "chat"
            st.rerun()




def render_app(user):
    # ۱. ایجاد یک فضای خالی در بالای صفحه برای نمایش پیام لودینگ
    loading_placeholder = st.empty()
    
    # ۲. نمایش پیام لودینگ (این کار باعث می‌شود فرم ورود فوراً از صفحه پاک شود)
    with loading_placeholder.container():
        st.info("⏳ در حال آماده‌سازی محیط یادگیری... لطفاً صبر کنید.")
        st.spinner() # اگر می‌خواهید اسپینر هم داشته باشید
    
    # ۳. انجام کارهای سنگین (اتصال به دیتابیس و دریافت چت‌ها)
    ensure_active_chat(user)
    
    # ۴. پاک کردن پیام لودینگ
    loading_placeholder.empty()
    
    # ۵. رندر کردن محیط اصلی
    render_sidebar(user)

    view = st.session_state.view

    if view == "profile":
        render_profile(user)
    
    elif view == "dashboard":
        render_dashboard(user)
    
    else:
        render_chat(user)

# ============================================================
# 8) ROUTER
# ============================================================

if st.session_state.user is None:
    render_auth()
else:
    render_app(st.session_state.user)