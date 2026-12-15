"""
Adapta - مدل یادگیرنده (منطق خالص؛ بدون LLM و بدون دیتابیس)

هم nodes.py (حافظه‌ی Agent) و هم async_runner.py (پروفایل/داشبورد) از همین‌جا
استفاده می‌کنند. ایمپورت سبک است، پس رابط کاربری چیزی از LLM بار نمی‌کند.

ساختار JSON (کلید: ("adapta", user_id, "learner") / "profile"):
{
  "version": 2,
  "name": "", "occupation": "", "language": "", "response_style": "",
  "interests": [], "notes": [],
  "goals": [{"text": "...", "due": "YYYY-MM-DD" | ""}],
  "last_session": {"subject": "", "summary": "", "date": "YYYY-MM-DD"},
  "subjects": {
    "SQL": {
      "level": "beginner|intermediate|advanced",
      "roadmap": ["SELECT", "WHERE", ...],
      "mastery": {"SELECT": {"score": 0.74, "source": "demonstrated|stated",
                             "attempts": 3, "last_practiced": "YYYY-MM-DD"}},
      "misconceptions": ["confuses WHERE and HAVING"],
      "next_step": ""
    }
  }
}
مدل فقط «مشاهده» پیشنهاد می‌دهد؛ عدد تسلط را کد این فایل حساب می‌کند.
"""

import logging
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("adapta.learner")

NAMESPACE_ROOT = "adapta"
PROFILE_KEY = "profile"
SCHEMA_VERSION = 2

MAX_ITEMS = 40
MAX_NOTES = 20
MAX_ROADMAP = 15
VALID_LEVELS = {"beginner", "intermediate", "advanced"}
SCALARS = {"name", "occupation", "language", "response_style"}

KNOWN_MIN = 0.8          # تسلط ≥ این مقدار = «بلد»
WEAK_MAX = 0.45          # تسلط < این مقدار = «ضعیف»
BASE_SCORE = 0.4         # شروع تسلط وقتی اولین بار در تمرین دیده می‌شود
STATED_KNOWN_SCORE = 0.7
STATED_WEAK_SCORE = 0.3
REVIEW_AFTER_DAYS = 7    # مبحث بلد، ولی چند روز تمرین نشده ← پیشنهاد مرور
ALPHA_UP = {"easy": 0.15, "medium": 0.25, "hard": 0.35}
ALPHA_DOWN = {"easy": 0.35, "medium": 0.25, "hard": 0.15}


# ============================================================
# مدل‌های خروجی LLM
# ============================================================


class ProfileChange(BaseModel):
    action: Literal["set", "add", "remove"] = Field(description="The type of change")
    field: Literal[
        "name", "occupation", "language", "response_style",
        "interests", "notes", "goals",
        "level", "next_step", "misconception",
    ] = Field(description="The profile field to change")
    subject: str = Field(default="", description="Required for level, next_step, misconception")
    value: str = Field(description="The value to set, add, or remove")
    due: str = Field(default="", description="Goal deadline as YYYY-MM-DD, only if the user gave a date")


class Observation(BaseModel):
    subject: str
    topic: str
    kind: Literal[
        "stated_known",
        "stated_weak",
        "answered_correct",
        "answered_wrong",
    ]
    difficulty: Literal["easy", "medium", "hard"] | None = None

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, value):
        if value == "":
            return None
        return value
    
class MemoryUpdate(BaseModel):
    changes: list[ProfileChange] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    roadmap_subject: str = ""
    roadmap: list[str] = Field(default_factory=list)
    session_subject: str = ""
    session_note: str = ""


# ============================================================
# ساخت و مهاجرت پروفایل
# ============================================================


def namespace(user_id: str) -> tuple:
    return (NAMESPACE_ROOT, user_id, "learner")


def today() -> date:
    return datetime.now(UTC).date()


def new_subject() -> dict:
    return {"level": "", "roadmap": [], "mastery": {}, "misconceptions": [], "next_step": ""}


def empty_profile() -> dict:
    return {
        "version": SCHEMA_VERSION, "name": "", "occupation": "", "language": "",
        "response_style": "", "interests": [], "notes": [], "goals": [],
        "last_session": {}, "subjects": {},
    }


def migrate(profile) -> dict:
    """هر ورودی (v1 یا v2 یا None) را به یک ساختار v2 تازه تبدیل می‌کند (کپی؛ ورودی تغییر نمی‌کند)."""
    p = empty_profile()
    if not isinstance(profile, dict):
        return p

    for k in SCALARS:
        if isinstance(profile.get(k), str):
            p[k] = profile[k]
    for k in ("interests", "notes"):
        if isinstance(profile.get(k), list):
            p[k] = [str(x) for x in profile[k]][:MAX_ITEMS]
    for g in profile.get("goals") or []:
        if isinstance(g, str) and g.strip():
            p["goals"].append({"text": g.strip(), "due": ""})
        elif isinstance(g, dict) and str(g.get("text", "")).strip():
            p["goals"].append({"text": str(g["text"]).strip(), "due": str(g.get("due") or "")})
    if isinstance(profile.get("last_session"), dict):
        p["last_session"] = dict(profile["last_session"])

    for name, e in (profile.get("subjects") or {}).items():
        if not isinstance(e, dict):
            continue
        ne = new_subject()
        ne["level"] = str(e.get("level") or "")
        ne["next_step"] = str(e.get("next_step") or "")
        ne["roadmap"] = [str(t) for t in (e.get("roadmap") or [])]
        ne["misconceptions"] = [str(t) for t in (e.get("misconceptions") or [])]
        ne["mastery"] = {t: dict(m) for t, m in (e.get("mastery") or {}).items() if isinstance(m, dict)}
        # v1: known / weak → تسلط
        for t in e.get("known") or []:
            ne["mastery"].setdefault(t, {"score": STATED_KNOWN_SCORE, "source": "stated",
                                         "attempts": 0, "last_practiced": ""})
        for t in e.get("weak") or []:
            ne["mastery"].setdefault(t, {"score": STATED_WEAK_SCORE, "source": "stated",
                                         "attempts": 0, "last_practiced": ""})
        p["subjects"][str(name)] = ne
    return p


# ============================================================
# ابزارهای داخلی
# ============================================================


def _days_since(iso: str | None, now: date) -> int | None:
    try:
        return (now - date.fromisoformat(iso)).days if iso else None
    except ValueError:
        return None


def _valid_date(s: str) -> str:
    try:
        return date.fromisoformat((s or "").strip()).isoformat()
    except ValueError:
        return ""


def _apply_list(items: list, action: str, value: str, cap: int) -> None:
    folded = value.casefold()
    if action == "add":
        if folded not in {i.casefold() for i in items}:
            if len(items) >= cap:
                items.pop(0)          # قدیمی‌ترین کنار می‌رود
            items.append(value)
    elif action == "remove":
        items[:] = [i for i in items if i.casefold() != folded]


def _apply_goal(goals: list, action: str, text: str, due: str) -> None:
    folded = text.casefold()
    existing = next((g for g in goals if g["text"].casefold() == folded), None)
    if action == "add":
        if existing:
            if _valid_date(due):
                existing["due"] = _valid_date(due)
            return
        if len(goals) >= MAX_ITEMS:
            goals.pop(0)
        goals.append({"text": text, "due": _valid_date(due)})
    elif action == "remove" and existing:
        goals.remove(existing)


def _score_map(mastery: dict) -> dict:
    return {k.casefold(): m for k, m in mastery.items()}



def _match_topic(entry: dict, topic: str) -> str:
    """
    نام Topic را با موضوعات موجود در mastery و roadmap تطبیق می‌دهد.

    اولویت:
    1. تطبیق دقیق پس از normalization
    2. تطبیق aliasهای صریح
    3. در غیر این صورت استفاده از نام جدید
    """

    topic = (topic or "").strip()[:60]

    if not topic:
        return ""

    normalized = normalize_label(topic)

    existing_topics = []

    mastery = entry.get("mastery", {})
    if isinstance(mastery, dict):
        existing_topics.extend(mastery.keys())

    roadmap = entry.get("roadmap", [])
    if isinstance(roadmap, list):
        existing_topics.extend(
            item for item in roadmap
            if isinstance(item, str)
        )

    # حذف نام‌های تکراری از فهرست موضوعات موجود
    unique_topics = []
    seen = set()

    for existing in existing_topics:
        normalized_existing = normalize_label(existing)

        if normalized_existing and normalized_existing not in seen:
            seen.add(normalized_existing)
            unique_topics.append(existing)

    # 1. تطبیق دقیق پس از normalization
    for existing in unique_topics:
        if normalize_label(existing) == normalized:
            return existing

    # 2. تطبیق aliasهای صریح
    group = find_alias_group(topic, TOPIC_ALIAS_GROUPS)

    if group:
        normalized_group = {
            normalize_label(alias)
            for alias in group
        }

        for existing in unique_topics:
            if normalize_label(existing) in normalized_group:
                return existing

        # اگر قبلاً وجود نداشته، نام canonical را برمی‌گردانیم.
        return group[0]

    # 3. موضوع جدید
    return topic




def _record(
    entry: dict,
    topic: str,
    kind: str,
    difficulty: str,
    iso: str,
) -> tuple[str, float]:

    # تطبیق نام موضوع پیش از دسترسی به mastery
    topic = _match_topic(entry, topic)

    if not topic:
        return "", 0.0

    # اطمینان از وجود ساختار mastery
    if not isinstance(entry.get("mastery"), dict):
        entry["mastery"] = {}

    m = entry["mastery"].get(topic)

    # -------------------------------------------------
    # User-stated knowledge
    # -------------------------------------------------

    if kind == "stated_known":

        if m is None:
            m = {
                "score": STATED_KNOWN_SCORE,
                "source": "stated",
                "attempts": 0,
            }

        elif m.get("source") != "demonstrated":

            m["score"] = max(
                m.get("score", 0.0),
                STATED_KNOWN_SCORE,
            )

    elif kind == "stated_weak":

        if m is None:
            m = {
                "score": STATED_WEAK_SCORE,
                "source": "stated",
                "attempts": 0,
            }

        elif m.get("source") != "demonstrated":

            m["score"] = min(
                m.get("score", 1.0),
                STATED_WEAK_SCORE,
            )

    # -------------------------------------------------
    # Demonstrated knowledge
    # -------------------------------------------------

    elif kind in ("answered_correct", "answered_wrong"):

        m = m or {
            "score": BASE_SCORE,
            "source": "demonstrated",
            "attempts": 0,
        }

        # محافظت در برابر difficulty نامعتبر
        if kind == "answered_correct":
            alpha = ALPHA_UP.get(difficulty, ALPHA_UP["medium"])

            m["score"] += alpha * (1 - m["score"])

        else:
            alpha = ALPHA_DOWN.get(difficulty, ALPHA_DOWN["medium"])

            m["score"] -= alpha * m["score"]

        m["source"] = "demonstrated"
        m["attempts"] = int(m.get("attempts", 0)) + 1

    else:
        # نوع مشاهده ناشناخته است؛ امتیاز را تغییر نمی‌دهیم.
        return topic, m["score"] if m else BASE_SCORE

    # -------------------------------------------------
    # Finalize
    # -------------------------------------------------

    m["score"] = round(
        max(0.0, min(1.0, float(m["score"]))),
        3,
    )

    m["last_practiced"] = iso

    entry["mastery"][topic] = m

    return topic, m["score"]


def _event(subject, topic, kind, correct, difficulty, mastery_after) -> dict:
    return {"subject": subject or "", "topic": topic, "kind": kind,
            "correct": correct, "difficulty": difficulty, "mastery_after": mastery_after}


def _progress(entry: dict) -> float | None:
    roadmap = entry["roadmap"]
    if not roadmap:
        return None
    scores = _score_map(entry["mastery"])
    done = sum(1 for t in roadmap if scores.get(t.casefold(), {}).get("score", 0) >= KNOWN_MIN)
    return done / len(roadmap)


def _recalc_level(entry: dict, key: str, events: list) -> None:
    """سطح را از پیشرفت نقشه‌ی راه به‌روز می‌کند؛ فقط با شواهد کافی (≥۳ مبحث اثبات‌شده)."""
    demonstrated = [m for m in entry["mastery"].values() if m.get("source") == "demonstrated"]
    progress = _progress(entry)
    if len(demonstrated) < 3 or progress is None:
        return
    level = "beginner" if progress < 0.35 else "intermediate" if progress < 0.7 else "advanced"
    if level != entry["level"]:
        entry["level"] = level
        events.append(_event(key, None, "level_assessed", None, None, round(progress, 3)))


# ============================================================
# اعمال خروجی مدل
# ============================================================



import re
import unicodedata
from datetime import date

# ---------------------------------------------------------
# 1. Normalization
# ---------------------------------------------------------

def normalize_label(value: str) -> str:
    """
    یکسان‌سازی ظاهری نام درس و موضوع.
    این تابع ترجمه یا تشخیص معنایی انجام نمی‌دهد.
    """
    if not value:
        return ""

    value = unicodedata.normalize("NFKC", str(value))
    value = value.strip().casefold()

    # یکسان‌سازی حروف عربی و فارسی
    value = value.replace("ي", "ی")
    value = value.replace("ى", "ی")
    value = value.replace("ك", "ک")

    # یکسان‌سازی فاصله و نیم‌فاصله
    value = value.replace("\u200c", " ")
    value = value.replace("\u200f", "")
    value = value.replace("\u200e", "")

    # یکسان‌سازی علائم نگارشی
    value = re.sub(r"[_\-–—]+", " ", value)
    value = re.sub(r"[^\w\s]", " ", value)

    # حذف فاصله‌های اضافی
    value = " ".join(value.split())

    return value


# ---------------------------------------------------------
# 2. Explicit aliases
# ---------------------------------------------------------
#
# هر مجموعه شامل نام‌هایی است که مطمئن هستیم به یک مفهوم
# اشاره می‌کنند.
#
# برای اضافه کردن معادل‌های جدید، فقط این بخش را توسعه بده.
#
# نکته: نام canonical باید اولین عضو هر گروه باشد.
# ---------------------------------------------------------

SUBJECT_ALIAS_GROUPS = [
    (
        "English",
        "English Language",
        "زبان انگلیسی",
        "انگلیسی",
    ),
    (
        "SQL Server",
        "Microsoft SQL Server",
        "SQL Server Database",
        "مایکروسافت اس کیو ال سرور",
    ),
]

TOPIC_ALIAS_GROUPS = [
    (
        "Present Simple",
        "Present Simple Tense",
        "حال ساده",
        "زمان حال ساده",
    ),
    (
        "Present Continuous",
        "Present Progressive",
        "حال استمراری",
        "زمان حال استمراری",
    ),
]


def find_alias_group(value: str, groups: list[tuple]) -> tuple | None:
    """
    گروه alias مربوط به یک مقدار را پیدا می‌کند.
    """
    normalized = normalize_label(value)

    if not normalized:
        return None

    for group in groups:
        normalized_group = {
            normalize_label(alias)
            for alias in group
        }

        if normalized in normalized_group:
            return group

    return None


# ---------------------------------------------------------
# 3. Resolve existing subject
# ---------------------------------------------------------

def resolve_subject_key(
    subject: str,
    subjects: dict,
) -> str | None:
    """
    نام ورودی را به یکی از کلیدهای موجود subjects متصل می‌کند.

    ترتیب:
    1. تطبیق دقیق پس از normalization
    2. تطبیق aliasهای صریح
    3. در غیر این صورت None

    این تابع هیچ رکورد جدیدی نمی‌سازد.
    """

    normalized = normalize_label(subject)

    if not normalized:
        return None

    # 1. تطبیق دقیق
    for existing_key in subjects:
        if normalize_label(existing_key) == normalized:
            return existing_key

    # 2. تطبیق alias
    group = find_alias_group(subject, SUBJECT_ALIAS_GROUPS)

    if group:
        normalized_group = {
            normalize_label(alias)
            for alias in group
        }

        for existing_key in subjects:
            if normalize_label(existing_key) in normalized_group:
                return existing_key

    return None


# ---------------------------------------------------------
# 4. Get or create subject
# ---------------------------------------------------------

def get_or_create_subject(
    subject: str,
    subjects: dict,
) -> tuple[dict | None, str]:
    """
    اگر درس موجود باشد، همان رکورد را برمی‌گرداند.
    اگر واقعاً جدید باشد، با نام canonical یا نام ورودی می‌سازد.
    """

    subject = (subject or "").strip()[:60]

    if not subject:
        return None, ""

    # ابتدا بررسی می‌کنیم آیا معادل موجودی دارد یا خیر.
    existing_key = resolve_subject_key(subject, subjects)

    if existing_key:
        return subjects[existing_key], existing_key

    # اگر alias شناخته‌شده‌ای است ولی هنوز وجود ندارد،
    # از نام canonical استفاده می‌کنیم.
    group = find_alias_group(subject, SUBJECT_ALIAS_GROUPS)

    if group:
        canonical = group[0]
        entry = subjects.setdefault(canonical, new_subject())
        return entry, canonical

    # موضوع واقعاً جدید
    entry = subjects.setdefault(subject, new_subject())

    return entry, subject


# ---------------------------------------------------------
# 5. Topic resolution
# ---------------------------------------------------------

def resolve_topic_name(topic: str, entry: dict) -> str:
    """
    نام موضوع را با roadmap و mastery موجود تطبیق می‌دهد.

    در این مرحله فقط aliasهای صریح و تطبیق نگارشی انجام می‌شود.
    """

    topic = (topic or "").strip()[:60]

    if not topic:
        return ""

    existing_topics = []

    # موضوعات mastery
    mastery = entry.get("mastery", {})

    if isinstance(mastery, dict):
        existing_topics.extend(mastery.keys())

    # موضوعات roadmap
    roadmap = entry.get("roadmap", [])

    if isinstance(roadmap, list):
        existing_topics.extend(
            item for item in roadmap
            if isinstance(item, str)
        )

    # 1. تطبیق دقیق پس از normalization
    normalized = normalize_label(topic)

    for existing in existing_topics:
        if normalize_label(existing) == normalized:
            return existing

    # 2. تطبیق aliasهای شناخته‌شده
    group = find_alias_group(topic, TOPIC_ALIAS_GROUPS)

    if group:
        normalized_group = {
            normalize_label(alias)
            for alias in group
        }

        for existing in existing_topics:
            if normalize_label(existing) in normalized_group:
                return existing

        # هنوز موضوعی با این alias ثبت نشده است.
        return group[0]

    # 3. موضوع جدید
    return topic


# ---------------------------------------------------------
# 6. Apply update
# ---------------------------------------------------------

def apply_update(
    profile,
    update: MemoryUpdate,
    now: date,
) -> tuple[dict, list]:
    """
    اعمال تغییرات روی پروفایل یادگیرنده.

    - ورودی profile تغییر نمی‌کند.
    - از ایجاد درس تکراری با تفاوت نگارشی جلوگیری می‌شود.
    - aliasهای شناخته‌شده به کلید موجود متصل می‌شوند.
    - نام موضوعات با mastery و roadmap موجود تطبیق داده می‌شود.
    """

    p = migrate(profile)

    iso = now.isoformat()
    subjects = p["subjects"]
    events: list[dict] = []

    # -----------------------------------------------------
    # Subject helper
    # -----------------------------------------------------

    def get_entry(subject: str):
        return get_or_create_subject(subject, subjects)

    # -----------------------------------------------------
    # Changes
    # -----------------------------------------------------

    for ch in update.changes:

        value = (ch.value or "").strip()

        if not value:
            continue

        field = ch.field
        action = ch.action

        if field in SCALARS:

            if action == "set":
                p[field] = value[:80]

        elif field in ("interests", "notes"):

            _apply_list(
                p[field],
                action,
                value[:120],
                MAX_NOTES if field == "notes" else MAX_ITEMS,
            )

        elif field == "goals":

            _apply_goal(
                p["goals"],
                action,
                value[:120],
                ch.due,
            )

        else:

            entry, key = get_entry(ch.subject)

            if entry is None:
                continue

            if field == "level":

                level = value.lower()

                if (
                    action == "set"
                    and level in VALID_LEVELS
                    and entry["level"] != level
                ):
                    entry["level"] = level

                    events.append(
                        _event(
                            key,
                            None,
                            "level_set",
                            None,
                            None,
                            None,
                        )
                    )

            elif field == "next_step":

                entry["next_step"] = (
                    value[:120] if action == "set" else ""
                )

            elif field == "misconception":

                _apply_list(
                    entry["misconceptions"],
                    action,
                    value[:120],
                    10,
                )

    # -----------------------------------------------------
    # Roadmap
    # -----------------------------------------------------

    touched = set()

    if update.roadmap and (update.roadmap_subject or "").strip():

        entry, key = get_entry(update.roadmap_subject)

        if entry is not None and not entry["roadmap"]:

            topics = []
            seen = set()

            for raw_topic in update.roadmap:

                topic = (raw_topic or "").strip()[:60]

                if not topic:
                    continue

                normalized = normalize_label(topic)

                if normalized not in seen:
                    seen.add(normalized)
                    topics.append(topic)

            if topics:

                entry["roadmap"] = topics[:MAX_ROADMAP]

                events.append(
                    _event(
                        key,
                        None,
                        "roadmap_created",
                        None,
                        None,
                        None,
                    )
                )

                touched.add(key)

    # -----------------------------------------------------
    # Observations
    # -----------------------------------------------------

    for ob in update.observations:

        entry, key = get_entry(ob.subject)

        if entry is None or not (ob.topic or "").strip():
            continue

        # نام موضوع را با موضوعات قبلی تطبیق می‌دهیم.

        topic, score = _record(
                            entry,
                            ob.topic,
                            ob.kind,
                            ob.difficulty,
                            iso,
                        )

        correct = (
            True
            if ob.kind == "answered_correct"
            else False
            if ob.kind == "answered_wrong"
            else None
        )

        events.append(
            _event(
                key,
                topic,
                ob.kind,
                correct,
                ob.difficulty,
                score,
            )
        )

        touched.add(key)

    # -----------------------------------------------------
    # Recalculate subject levels
    # -----------------------------------------------------

    for key in touched:

        _recalc_level(
            subjects[key],
            key,
            events,
        )

    # -----------------------------------------------------
    # Session
    # -----------------------------------------------------

    note = (update.session_note or "").strip()

    if note:

        raw_subject = (
            (update.session_subject or "").strip()[:60]
        )

        # برای session فقط نام موجود را resolve می‌کنیم.
        # اگر درس جدیدی باشد، صرفاً به خاطر session نمی‌سازیم.
        resolved_subject = resolve_subject_key(
            raw_subject,
            subjects,
        )

        session_subject = (
            resolved_subject
            if resolved_subject
            else raw_subject
        )

        if (p.get("last_session") or {}).get("date") != iso:

            events.append(
                _event(
                    session_subject,
                    None,
                    "session_start",
                    None,
                    None,
                    None,
                )
            )

        p["last_session"] = {
            "subject": session_subject,
            "summary": note[:200],
            "date": iso,
        }

    return p, events

def apply_assessment_scores(
    profile: dict,
    subject: str,
    topic_scores: dict[str, float],
    now: date,
    attempt_id: str,
) -> tuple[dict, list]:
    """Update topic mastery using an official assessment result."""
    p = migrate(profile)

    subject = (subject or "").strip()[:60]
    attempt_id = (attempt_id or "").strip()

    if not subject:
        raise ValueError("Assessment subject is required.")

    if not attempt_id:
        raise ValueError("Assessment attempt ID is required.")

    if not topic_scores:
        raise ValueError("At least one topic score is required.")

    validated_scores = {}

    for topic_name, raw_score in topic_scores.items():
        topic_name = (topic_name or "").strip()[:60]

        if not topic_name:
            raise ValueError("Assessment topic cannot be empty.")

        if isinstance(raw_score, bool):
            raise ValueError("Topic score must be a number.")

        score = float(raw_score)

        if not 0.0 <= score <= 1.0:
            raise ValueError("Topic score must be between 0 and 1.")

        validated_scores[topic_name] = round(score, 3)

    subjects = p["subjects"]

    subject_key = next(
        (
            key
            for key in subjects
            if key.casefold() == subject.casefold()
        ),
        subject,
    )

    entry = subjects.setdefault(subject_key, new_subject())
    iso = now.isoformat()
    events = []

    for topic_name, score in validated_scores.items():
        topic = _match_topic(entry, topic_name)
        mastery = entry["mastery"].get(topic, {})

        recorded_attempt_ids = mastery.get(
            "assessment_attempt_ids",
            [],
        )

        if attempt_id in recorded_attempt_ids:
            continue

        mastery["score"] = score
        mastery["source"] = "demonstrated"
        mastery["assessment_score"] = score
        mastery["assessment_attempts"] = int(
            mastery.get("assessment_attempts", 0)
        ) + 1
        mastery["assessment_attempt_ids"] = (
            recorded_attempt_ids + [attempt_id]
        )[-100:]
        mastery["last_assessed"] = iso
        mastery["last_practiced"] = iso

        entry["mastery"][topic] = mastery

        events.append(
            _event(
                subject_key,
                topic,
                "assessment_result",
                None,
                None,
                score,
            )
        )

    if events:
        _recalc_level(entry, subject_key, events)

    return p, events

# ============================================================
# نمایش‌ها
# ============================================================


def subject_summary(entry: dict, now: date) -> dict:
    mastery = entry["mastery"]
    known = [t for t, m in mastery.items() if m["score"] >= KNOWN_MIN]
    weak = [t for t, m in mastery.items() if m["score"] < WEAK_MAX]
    review = [
        t for t in known
        if mastery[t].get("source") == "demonstrated"
        and (_days_since(mastery[t].get("last_practiced"), now) or 0) >= REVIEW_AFTER_DAYS
    ]
    scores = _score_map(mastery)
    todo = [t for t in entry["roadmap"] if scores.get(t.casefold(), {}).get("score", 0) < KNOWN_MIN]
    progress = _progress(entry)
    not_started = [
        t for t in entry["roadmap"]
        if t.casefold() not in scores
    ]
    return {
        "level": entry["level"], "known": known, "weak": weak, "review_due": review,
        "misconceptions": entry["misconceptions"], "next_step": entry["next_step"],
        "roadmap_next": todo[:3],
        "progress_pct": None if progress is None else round(progress * 100),
        "not_started": not_started,
    }


def prompt_view(profile: dict, now: date, include_roadmap: bool = False) -> str:
    """نمای فشرده برای prompt (فیلدهای خالی حذف می‌شوند). profile باید migrate شده باشد."""
    import json

    view: dict = {"today": now.isoformat()}
    for k in ("name", "occupation", "language", "response_style"):
        if profile.get(k):
            view[k] = profile[k]
    for k in ("interests", "notes"):
        if profile.get(k):
            view[k] = profile[k]
    goals = [g["text"] + (f" (due {g['due']})" if g.get("due") else "") for g in profile["goals"]]
    if goals:
        view["goals"] = goals
    ls = profile.get("last_session") or {}
    if ls.get("summary"):
        view["last_session"] = f"{ls.get('date', '')} {ls.get('subject', '')}: {ls['summary']}".strip()

    subjects = {}
    for name, entry in profile["subjects"].items():
        s = {k: v for k, v in subject_summary(entry, now).items() if v not in ("", [], None)}
        if include_roadmap and entry["roadmap"]:
            s["roadmap"] = entry["roadmap"]
        subjects[name] = s
    if subjects:
        view["subjects"] = subjects
    return json.dumps(view, ensure_ascii=False, separators=(",", ":"))


def dashboard_view(profile, now: date) -> list:
    """لیست موضوع‌ها برای پروفایل/داشبورد."""
    p = migrate(profile)
    out = []
    for name, entry in p["subjects"].items():
        scores = _score_map(entry["mastery"])
        roadmap = []
        for t in entry["roadmap"]:
            m = scores.get(t.casefold())
            status = "todo" if not m else "mastered" if m["score"] >= KNOWN_MIN else "learning"
            roadmap.append({"topic": t, "status": status, "score": (m or {}).get("score")})
        out.append({"subject": name, **subject_summary(entry, now),
                    "level": entry["level"] or "—", "roadmap": roadmap,
                    "mastery": entry["mastery"]})
    return out


def about_view(profile) -> dict:
    p = migrate(profile)
    return {k: p[k] for k in ("name", "occupation", "language", "response_style",
                              "interests", "notes", "goals", "last_session")}


# ============================================================
# ثبت رویداد (sink توسط runner تنظیم می‌شود)
# ============================================================

_event_sink = None


def set_event_sink(fn) -> None:
    global _event_sink
    _event_sink = fn


async def emit_events(user_id: str, thread_id: str, events: list) -> None:
    if not events or _event_sink is None:
        return
    try:
        await _event_sink(user_id, thread_id, events)
    except Exception:
        logger.exception("event sink failed")