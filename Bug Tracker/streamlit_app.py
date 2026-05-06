import streamlit as st
import requests
import os
from datetime import datetime

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
BASE_URL = "http://localhost:5000"

PRIORITIES = ["Low", "Medium", "High", "Critical"]
SEVERITIES = ["Minor", "Major", "Blocker"]
STATUSES   = ["Open", "In Progress", "Resolved", "Closed"]

PRIORITY_COLORS = {
    "Low": "#e8f5e9", "Medium": "#fff8e1",
    "High": "#ffebee", "Critical": "#ede7f6"
}
PRIORITY_TEXT = {
    "Low": "#2e7d32", "Medium": "#f57c00",
    "High": "#c62828", "Critical": "#5e35b1"
}

SEVERITY_COLORS = {
    "Minor": "#eceff1", "Major": "#fff3e0", "Blocker": "#ffebee"
}
SEVERITY_TEXT = {
    "Minor": "#455a64", "Major": "#ef6c00", "Blocker": "#b71c1c"
}

STATUS_COLORS = {
    "Open": "#e3f2fd", "In Progress": "#fff8e1",
    "Resolved": "#e8f5e9", "Closed": "#f5f5f5"
}
STATUS_TEXT = {
    "Open": "#1e88e5", "In Progress": "#f9a825",
    "Resolved": "#2e7d32", "Closed": "#616161"
}

# ─────────────────────────────────────────────────────────────────────────────
# PAGE SETUP
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="BugTracker Pro",
    page_icon="🐛",
    layout="wide"
)

# ─────────────────────────────────────────────────────────────────────────────
# MATERIAL UI STYLE
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    background: radial-gradient(circle at top left, #eef2ff, #f8fafc);
    color: #0f172a;
}

/* ───────── SIDEBAR ───────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a, #1e293b);
    border-right: 1px solid rgba(255,255,255,0.1);
}
section[data-testid="stSidebar"] * {
    color: #e5e7eb !important;
}

/* ───────── HEADER ───────── */
.header-bar {
    background: linear-gradient(135deg, #6366f1, #22d3ee);
    border-radius: 18px;
    padding: 28px 32px;
    margin-bottom: 28px;
    box-shadow: 0 20px 40px rgba(99,102,241,0.35);
}
.header-title {
    font-size: 28px;
    font-weight: 800;
    color: white;
}
.header-sub {
    font-size: 14px;
    color: rgba(255,255,255,0.85);
}

/* ───────── GLASS CARD ───────── */
.glass-card {
    background: rgba(255,255,255,0.7);
    backdrop-filter: blur(16px);
    border-radius: 18px;
    border: 1px solid rgba(255,255,255,0.5);
    padding: 20px 22px;
    box-shadow: 0 15px 40px rgba(0,0,0,0.08);
    transition: all .25s ease;
}

.glass-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 30px 60px rgba(0,0,0,0.15);
}

/* ───────── STATS ───────── */
.stat-number {
    font-size: 42px;
    font-weight: 800;
    background: linear-gradient(90deg, #6366f1, #22d3ee);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.stat-label {
    font-size: 13px;
    font-weight: 600;
    color: #64748b;
    margin-top: 6px;
    text-transform: uppercase;
}

/* ───────── BUG CARD ───────── */
.bug-title {
    font-size: 17px;
    font-weight: 700;
}
.bug-id {
    font-size: 12px;
    color: #94a3b8;
    font-weight: 600;
}

/* ───────── BADGES ───────── */
.badge {
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: .4px;
    margin-right: 6px;
}

/* ───────── FORMS ───────── */
.stForm {
    background: rgba(255,255,255,0.75);
    backdrop-filter: blur(14px);
    border-radius: 16px;
    border: 1px solid rgba(255,255,255,.6);
}

/* ───────── BUTTONS ───────── */
.stButton > button {
    background: linear-gradient(135deg, #6366f1, #22d3ee);
    color: white;
    border-radius: 12px;
    font-weight: 700;
    padding: 10px 22px;
    box-shadow: 0 10px 24px rgba(99,102,241,.4);
}
.stButton > button:hover {
    filter: brightness(1.1);
    transform: translateY(-1px);
}

/* ───────── COMMENTS ───────── */
.comment-bubble {
    background: rgba(248,250,252,.8);
    border-left: 5px solid #6366f1;
    padding: 14px 18px;
    border-radius: 14px;
}

/* ───────── LOGIN ───────── */
.login-wrapper {
    background: rgba(255,255,255,.75);
    backdrop-filter: blur(20px);
    border-radius: 24px;
    padding: 40px;
    box-shadow: 0 40px 100px rgba(0,0,0,.2);
}
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# SESSION
# ─────────────────────────────────────────────────────────────────────────────
if "user" not in st.session_state:
    st.session_state.user = None


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def api(method, path, **kwargs):
    try:
        r = getattr(requests, method)(f"{BASE_URL}{path}", **kwargs)
        return r.json() if r.ok else None
    except Exception:
        return None

def chip(text, bg, fg):
    return f'<span class="chip" style="background:{bg};color:{fg}">{text}</span>'

def p_chip(v):  return chip(v, PRIORITY_COLORS[v], PRIORITY_TEXT[v])
def s_chip(v):  return chip(v, SEVERITY_COLORS[v], SEVERITY_TEXT[v])
def st_chip(v): return chip(v, STATUS_COLORS[v], STATUS_TEXT[v])

def fmt_date(d):
    return datetime.fromisoformat(d).strftime("%b %d, %Y %H:%M")

def is_admin():
    return st.session_state.user and st.session_state.user["role"] == "admin"

def dev_id():
    return st.session_state.user.get("developer_id")


# ─────────────────────────────────────────────────────────────────────────────
# LOGIN
# ─────────────────────────────────────────────────────────────────────────────
if not st.session_state.user:
    st.markdown("<div class='card' style='max-width:420px;margin:auto'>"
                "<h2>🐛 BugTracker Pro</h2>"
                "<p>Sign in to continue</p></div>", unsafe_allow_html=True)

    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign In"):
            res = api("post", "/login", json={"username": u, "password": p})
            if res and "error" not in res:
                st.session_state.user = res
                st.rerun()
            else:
                st.error("Invalid credentials")
    st.stop()

user = st.session_state.user

# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🐛 BugTracker")
    st.markdown(f"**{user['name']}**")

    pages = ["Dashboard", "Bugs"]
    if is_admin():
        pages += ["Report Bug", "Developers"]

    page = st.radio("Navigation", pages)

    if st.button("Logout"):
        st.session_state.user = None
        st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
if page == "Dashboard":
    st.markdown(
        "<div class='header-bar'><div class='header-title'>Dashboard</div>"
        "<div class='header-sub'>System overview</div></div>",
        unsafe_allow_html=True
    )

    params = {} if is_admin() else {"developer_id": dev_id()}
    stats = api("get", "/stats", params=params) or {}

    cols = st.columns(4)
    for c, k in zip(cols, ["total", "open", "in_progress", "resolved"]):
        c.markdown(
            f"<div class='card'><div class='stat-number'>{stats.get(k,0)}</div>"
            f"<div>{k.replace('_',' ').title()}</div></div>",
            unsafe_allow_html=True
        )

# ─────────────────────────────────────────────────────────────────────────────
# BUGS
# ─────────────────────────────────────────────────────────────────────────────
elif page == "Bugs":
    st.markdown(
        "<div class='header-bar'><div class='header-title'>Bugs</div>"
        "<div class='header-sub'>Manage bug lifecycle</div></div>",
        unsafe_allow_html=True
    )

    params = {} if is_admin() else {"assigned_to": dev_id()}
    bugs = api("get", "/bugs", params=params) or []

    for b in bugs:
        st.markdown(
            f"""
            <div class="card">
              <b>{b['title']}</b><br>
              <small>#{b['id']} · {fmt_date(b['created_at'])}</small><br><br>
              {p_chip(b['priority'])}
              {s_chip(b['severity'])}
              {st_chip(b['status'])}
            </div>
            """,
            unsafe_allow_html=True
        )

# ─────────────────────────────────────────────────────────────────────────────
# REPORT BUG (ADMIN)
# ─────────────────────────────────────────────────────────────────────────────
elif page == "Report Bug" and is_admin():
    st.markdown(
        "<div class='header-bar'><div class='header-title'>Report Bug</div></div>",
        unsafe_allow_html=True
    )

    with st.form("bug"):
        title = st.text_input("Title")
        desc = st.text_area("Description")
        pr = st.selectbox("Priority", PRIORITIES)
        sv = st.selectbox("Severity", SEVERITIES)
        if st.form_submit_button("Submit"):
            api("post", "/bugs", json={
                "role": "admin",
                "title": title,
                "description": desc,
                "priority": pr,
                "severity": sv
            })
            st.success("Bug reported")

# ─────────────────────────────────────────────────────────────────────────────
# DEVELOPERS (ADMIN)
# ─────────────────────────────────────────────────────────────────────────────
elif page == "Developers" and is_admin():
    st.markdown(
        "<div class='header-bar'><div class='header-title'>Developers</div></div>",
        unsafe_allow_html=True
    )

    devs = api("get", "/developers") or []
    for d in devs:
        st.markdown(
            f"<div class='card'><b>{d['name']}</b><br>"
            f"<small>{d['email']}</small></div>",
            unsafe_allow_html=True
        )