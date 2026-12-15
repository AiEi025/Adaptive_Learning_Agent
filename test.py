from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="داشبورد یادگیری تطبیقی",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.block-container { padding-top: 1rem; max-width: 1400px; }
.main-header { font-size: 1.9rem; font-weight: 800; color: #1E3A8A; margin: 0; }
.sub-header { font-size: 0.9rem; color: #6B7280; margin-bottom: 1rem; }
.filter-chip { display:inline-block; padding: 4px 12px; margin: 2px; background: #DBEAFE;
               color: #1E40AF; border-radius: 16px; font-size: 0.85rem; font-weight: 500; }
div[data-testid="stMetric"] { background: linear-gradient(135deg,#F8FAFC,#EFF6FF);
    padding: 14px 16px; border-radius: 12px; border: 1px solid #E5E7EB; }
div[data-testid="stMetricLabel"] { font-size: 0.85rem !important; color: #6B7280 !important; }
div[data-testid="stMetricValue"] { font-size: 1.7rem !important; color: #1E293B !important; font-weight: 700 !important; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 2px solid #E5E7EB; }
.stTabs [data-baseweb="tab"] { padding: 10px 20px; border-radius: 8px 8px 0 0; font-weight: 600; }
.stTabs [aria-selected="true"] { background: #EFF6FF; color: #1E40AF; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_data():
    np.random.seed(42)
    dates = pd.date_range(end=datetime.today(), periods=90, freq="D")
    subjects = ["ریاضی", "علوم", "ادبیات", "تاریخ"]
    skills = ["حل مسئله", "تفکر منطقی", "خواندن", "نوشتن"]
    rows = []
    for d in dates:
        off = (d - dates[0]).days
        for subj in subjects:
            for sk in skills:
                for _ in range(np.random.randint(0, 3)):
                    rows.append({
                        "date": d, "subject": subj, "skill": sk,
                        "score": float(np.clip(np.random.normal(65 + off*0.15, 8), 0, 100)),
                        "time_spent": float(max(0, np.random.normal(15, 5))),
                        "completed": int(np.random.choice([0, 1], p=[0.35, 0.65])),
                    })
    return pd.DataFrame(rows), subjects, skills


df, ALL_SUBJECTS, ALL_SKILLS = load_data()

for k in ["selected_subject", "selected_skill"]:
    st.session_state.setdefault(k, None)

st.markdown('<div class="main-header">🎓 داشبورد یادگیری تطبیقی</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">تحلیل تعاملی — روی نمودارها کلیک کنید تا فیلتر شوند</div>',
            unsafe_allow_html=True)

# ---------- Sidebar ----------
with st.sidebar:
    st.header("🎛️ فیلترها")
    min_d, max_d = df["date"].min().date(), df["date"].max().date()
    date_range = st.date_input("📅 بازه زمانی",
                                value=(max_d - timedelta(days=30), max_d),
                                min_value=min_d, max_value=max_d)
    subjects = st.multiselect("📚 درس‌ها", ALL_SUBJECTS, default=ALL_SUBJECTS)
    skills = st.multiselect("🧠 مهارت‌ها", ALL_SKILLS, default=ALL_SKILLS)

    st.divider()
    st.markdown("**🔗 فیلترهای تعاملی:**")
    has_chip = False
    if st.session_state.selected_subject:
        st.markdown(f'<span class="filter-chip">📚 {st.session_state.selected_subject}</span>',
                    unsafe_allow_html=True)
        has_chip = True
    if st.session_state.selected_skill:
        st.markdown(f'<span class="filter-chip">🧠 {st.session_state.selected_skill}</span>',
                    unsafe_allow_html=True)
        has_chip = True
    if not has_chip:
        st.caption("👆 روی نمودارها کلیک کنید")

    if st.button("🔄 پاک کردن فیلترها", use_container_width=True, type="primary"):
        st.session_state.selected_subject = None
        st.session_state.selected_skill = None
        st.rerun()

# ---------- Apply filters ----------
start_date, end_date = (date_range if isinstance(date_range, tuple) and len(date_range) == 2
                        else (min_d, max_d))

filtered = df[
    (df["date"] >= pd.to_datetime(start_date)) &
    (df["date"] <= pd.to_datetime(end_date)) &
    (df["subject"].isin(subjects)) &
    (df["skill"].isin(skills))
]
if st.session_state.selected_subject:
    filtered = filtered[filtered["subject"] == st.session_state.selected_subject]
if st.session_state.selected_skill:
    filtered = filtered[filtered["skill"] == st.session_state.selected_skill]

if filtered.empty:
    st.warning("⚠️ داده‌ای با این فیلترها یافت نشد.")
    st.stop()

# ---------- KPI ----------
avg_score = filtered["score"].mean()
total_time = filtered["time_spent"].sum() / 60
completion = filtered["completed"].mean() * 100

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("📊 میانگین امتیاز", f"{avg_score:.1f}", f"{avg_score-65:+.1f}")
c2.metric("⏱️ زمان مطالعه", f"{total_time:.1f} ساعت")
c3.metric("✅ نرخ تکمیل", f"{completion:.0f}%")
c4.metric("📝 فعالیت‌ها", f"{len(filtered):,}")
c5.metric("📅 روزهای فعال", f"{filtered['date'].nunique()}")

st.divider()

# ---------- Tabs ----------
tab1, tab2, tab3, tab4 = st.tabs(["📊 نمای کلی", "🧠 مهارت‌ها", "📅 فعالیت", "🤖 بینش‌ها"])

# ============ TAB 1 ============
with tab1:
    col_l, col_r = st.columns([1.6, 1])
    with col_l:
        st.subheader("📈 روند پیشرفت روزانه")
        daily = filtered.groupby("date").agg(score=("score", "mean"),
                                              time=("time_spent", "sum")).reset_index()
        fig = px.line(daily, x="date", y="score", markers=True, custom_data=["time"])
        fig.update_traces(
            line=dict(color="#3B82F6", width=2.5), marker=dict(size=7, color="#1D4ED8"),
            hovertemplate="<b>%{x|%Y-%m-%d}</b><br>امتیاز: %{y:.1f}<br>زمان: %{customdata[0]:.0f} دقیقه<extra></extra>",
        )
        fig.update_layout(height=340, margin=dict(t=10, b=10, l=10, r=10),
                          xaxis_title=None, yaxis_title="امتیاز")
        st.plotly_chart(fig, use_container_width=True)

    with col_r:
        st.subheader("📚 زمان به تفکیک درس")
        subj_t = (filtered.groupby("subject")["time_spent"].sum()
                  .reset_index().sort_values("time_spent"))
        fig = px.bar(subj_t, x="time_spent", y="subject", orientation="h",
                     color="time_spent", color_continuous_scale="Blues",
                     text=subj_t["time_spent"].round(0).astype(int))
        fig.update_traces(texttemplate="%{text} د", textposition="outside",
                          hovertemplate="<b>%{y}</b><br>%{x:.0f} دقیقه<extra></extra>")
        fig.update_layout(height=340, showlegend=False, coloraxis_showscale=False,
                          margin=dict(t=10, b=10, l=10, r=10), xaxis_title=None, yaxis_title=None)
        event = st.plotly_chart(fig, use_container_width=True,
                                on_select="rerun", selection_mode="points", key="subj_bar")
        if event and event.selection and event.selection.points:
            clicked = event.selection.points[0].get("y")
            if clicked and clicked != st.session_state.selected_subject:
                st.session_state.selected_subject = clicked
                st.rerun()
        st.caption("👆 روی میله کلیک کنید تا کل داشبورد فیلتر شود")

# ============ TAB 2 ============
with tab2:
    col_l, col_r = st.columns(2)
    with col_l:
        st.subheader("🕸️ نمایه مهارت‌ها")
        skill_s = filtered.groupby("skill")["score"].mean().reset_index()
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=skill_s["score"].tolist() + [skill_s["score"].iloc[0]],
            theta=skill_s["skill"].tolist() + [skill_s["skill"].iloc[0]],
            fill="toself", line=dict(color="#3B82F6", width=2.5),
            name="امتیاز", fillcolor="rgba(59,130,246,0.25)",
        ))
        fig.add_trace(go.Scatterpolar(
            r=[80] * len(skill_s), theta=skill_s["skill"], mode="lines",
            line=dict(color="#F59E0B", width=2, dash="dot"), name="هدف ۸۰",
        ))
        fig.update_layout(height=380, polar=dict(radialaxis=dict(range=[0, 100], gridcolor="#E5E7EB")),
                          margin=dict(t=30, b=30, l=30, r=30))
        st.plotly_chart(fig, use_container_width=True)

    with col_r:
        st.subheader("📊 امتیاز مهارت‌ها")
        fig = px.bar(skill_s.sort_values("score"), x="score", y="skill", orientation="h",
                     color="score", color_continuous_scale="RdYlGn",
                     text=skill_s["score"].round(1))
        fig.update_traces(texttemplate="%{text}", textposition="outside")
        fig.update_layout(height=380, showlegend=False, coloraxis_showscale=False,
                          margin=dict(t=10, b=10, l=10, r=10), xaxis_title=None, yaxis_title=None)
        event = st.plotly_chart(fig, use_container_width=True,
                                on_select="rerun", selection_mode="points", key="skill_bar")
        if event and event.selection and event.selection.points:
            clicked = event.selection.points[0].get("y")
            if clicked and clicked != st.session_state.selected_skill:
                st.session_state.selected_skill = clicked
                st.rerun()
        st.caption("👆 روی میله کلیک کنید")

    st.subheader("🔍 ارتباط زمان مطالعه و امتیاز (اندازه = تعداد فعالیت‌ها)")
    sc = (filtered.groupby(["subject", "skill"])
          .agg(time=("time_spent", "sum"), score=("score", "mean"),
               n=("completed", "count")).reset_index())
    fig = px.scatter(sc, x="time", y="score", size="n", color="subject",
                     hover_data=["skill"], size_max=45,
                     color_discrete_sequence=px.colors.qualitative.Set2)
    fig.update_layout(height=380, margin=dict(t=10, b=10, l=10, r=10),
                      xaxis_title="زمان (دقیقه)", yaxis_title="امتیاز")
    st.plotly_chart(fig, use_container_width=True)

# ============ TAB 3 ============
with tab3:
    col_a, col_b = st.columns([1.5, 1])
    with col_a:
        st.subheader("🔥 هیت‌مپ فعالیت روزانه")
        act = filtered.groupby("date").size().reset_index(name="n")
        act["day"] = act["date"].dt.day_name()
        act["week"] = act["date"].dt.isocalendar().week
        pivot = act.pivot_table(index="day", columns="week", values="n",
                                aggfunc="sum").fillna(0)
        fig = go.Figure(go.Heatmap(
            z=pivot.values, x=[f"هفته {w}" for w in pivot.columns],
            y=pivot.index, colorscale="YlOrRd",
            text=pivot.values.astype(int), texttemplate="%{text}",
            colorbar=dict(title="فعالیت"),
        ))
        fig.update_layout(height=340, yaxis_autorange="reversed",
                          margin=dict(t=10, b=10, l=10, r=10))
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.subheader("⏱️ توزیع زمان مطالعه")
        fig = px.histogram(filtered, x="time_spent", nbins=25,
                           color_discrete_sequence=["#8B5CF6"])
        fig.update_layout(height=340, margin=dict(t=10, b=10, l=10, r=10),
                          xaxis_title="دقیقه", yaxis_title="تعداد", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("📊 زمان مطالعه هفتگی به تفکیک درس")
    w = filtered.copy()
    w["week"] = w["date"].dt.strftime("هفته %W")
    wg = w.groupby(["week", "subject"])["time_spent"].sum().reset_index()
    fig = px.bar(wg, x="week", y="time_spent", color="subject", barmode="stack",
                 color_discrete_sequence=px.colors.qualitative.Set2)
    fig.update_layout(height=340, margin=dict(t=10, b=10, l=10, r=10),
                      xaxis_title=None, yaxis_title="دقیقه")
    st.plotly_chart(fig, use_container_width=True)

# ============ TAB 4 ============
with tab4:
    col_l, col_r = st.columns(2)
    with col_l:
        st.subheader("📉 قیف تکمیل تکالیف")
        tot = len(filtered)
        comp = int(filtered["completed"].sum())
        fig = go.Figure(go.Funnel(
            y=["شروع شده", "مشاهده شده", "تلاش اول", "تکمیل شده"],
            x=[tot, int(tot * 0.88), int(tot * 0.72), comp],
            textinfo="value+percent initial",
            marker=dict(color=["#93C5FD", "#60A5FA", "#3B82F6", "#1D4ED8"]),
        ))
        fig.update_layout(height=380, margin=dict(t=10, b=10, l=10, r=10))
        st.plotly_chart(fig, use_container_width=True)

    with col_r:
        st.subheader("🎯 توزیع نمرات")
        fig = px.box(filtered, x="subject", y="score", color="subject",
                     color_discrete_sequence=px.colors.qualitative.Set2)
        fig.update_layout(height=380, showlegend=False,
                          margin=dict(t=10, b=10, l=10, r=10),
                          xaxis_title=None, yaxis_title="امتیاز")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("🤖 توصیه‌های هوشمند")
    if len(filtered) > 0:
        skill_perf = filtered.groupby("skill")["score"].mean()
        subj_time = filtered.groupby("subject")["time_spent"].sum()
        weakest = skill_perf.idxmin()
        strongest = skill_perf.idxmax()
        least_t = subj_time.idxmin()

        col1, col2, col3 = st.columns(3)
        col1.error(f"**🔴 ضعیف‌ترین مهارت: {weakest}**\n\nامتیاز: {skill_perf[weakest]:.1f}\n\nپیشنهاد: ۲ جلسه تمرین تعاملی")
        col2.success(f"**🟢 قوی‌ترین مهارت: {strongest}**\n\nامتیاز: {skill_perf[strongest]:.1f}\n\nپیشنهاد: مباحث پیشرفته")
        col3.warning(f"**🟡 کمترین زمان: {least_t}**\n\n{int(subj_time[least_t])} دقیقه\n\nپیشنهاد: ۲۰ دقیقه بیشتر")