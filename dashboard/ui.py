"""Shared Streamlit UI styles and helpers - vibrant market dashboard theme."""

import streamlit as st


CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,500;0,9..40,600;0,9..40,700;0,9..40,800;1,9..40,400&family=IBM+Plex+Mono:wght@500;600&display=swap');

:root {
  --ink: #0b1220;
  --ink-soft: #1e293b;
  --muted: #475569;
  --paper: #fffdf8;
  --panel: #ffffff;
  --teal: #0d9488;
  --teal-deep: #0f766e;
  --cyan: #0891b2;
  --sky: #38bdf8;
  --coral: #f97316;
  --amber: #f59e0b;
  --rose: #e11d48;
  --lime: #16a34a;
  --mint: #ecfdf5;
  --sand: #fff7ed;
  --line: rgba(15, 23, 42, 0.10);
  --shadow: 0 10px 28px rgba(15, 23, 42, 0.10);
  --radius: 14px;
  --font: 'DM Sans', 'Segoe UI', sans-serif;
  --mono: 'IBM Plex Mono', ui-monospace, monospace;
}

html, body, [class*="css"] {
  font-family: var(--font);
}

.stApp {
  color: var(--ink);
  background:
    radial-gradient(1200px 500px at 8% -10%, rgba(56, 189, 248, 0.35), transparent 55%),
    radial-gradient(900px 480px at 92% 0%, rgba(249, 115, 22, 0.28), transparent 50%),
    radial-gradient(700px 420px at 50% 110%, rgba(13, 148, 136, 0.22), transparent 55%),
    linear-gradient(165deg, #ecfeff 0%, #fff7ed 42%, #f0fdfa 100%);
  background-attachment: fixed;
}

/* Hide Streamlit header chrome clutter a bit */
header[data-testid="stHeader"] {
  background: transparent;
}

/* Main content readability */
section[data-testid="stMain"],
section.main,
div[data-testid="stAppViewContainer"] > .main {
  color: var(--ink) !important;
}
section[data-testid="stMain"] .block-container {
  padding-top: 1.4rem;
  padding-bottom: 2.5rem;
  max-width: 1200px;
}

section[data-testid="stMain"] h1,
section[data-testid="stMain"] h2,
section[data-testid="stMain"] h3,
section[data-testid="stMain"] h4,
section[data-testid="stMain"] h5,
section[data-testid="stMain"] h6,
div[data-testid="stMarkdownContainer"] h1,
div[data-testid="stMarkdownContainer"] h2,
div[data-testid="stMarkdownContainer"] h3,
div[data-testid="stMarkdownContainer"] h4,
div[data-testid="stHeadingWithActionElements"],
div[data-testid="stHeadingWithActionElements"] *,
.stHeading,
.stSubheader {
  color: var(--ink) !important;
  opacity: 1 !important;
  font-weight: 700 !important;
}

section[data-testid="stMain"] p,
section[data-testid="stMain"] label,
section[data-testid="stMain"] .stMarkdown,
section[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
section[data-testid="stMain"] [data-testid="stWidgetLabel"],
section[data-testid="stMain"] [data-testid="stWidgetLabel"] p {
  color: var(--ink-soft) !important;
}
section[data-testid="stMain"] [data-testid="stCaptionContainer"],
section[data-testid="stMain"] [data-testid="stCaptionContainer"] * {
  color: var(--muted) !important;
}

/* Sidebar - deep teal night with coral accent rail */
section[data-testid="stSidebar"] {
  background:
    linear-gradient(180deg, #042f2e 0%, #0f766e 48%, #134e4a 100%) !important;
  border-right: 3px solid var(--coral);
}
section[data-testid="stSidebar"] > div {
  background: transparent !important;
}
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
  color: #ecfdf5 !important;
}
section[data-testid="stSidebar"] .stSelectbox label,
section[data-testid="stSidebar"] .stRadio label {
  color: #99f6e4 !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {
  border-radius: 10px !important;
  margin: 0.15rem 0 !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"]:hover {
  background: rgba(255, 255, 255, 0.10) !important;
}
section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-selected="true"] {
  background: linear-gradient(90deg, rgba(249, 115, 22, 0.35), rgba(56, 189, 248, 0.18)) !important;
  border-left: 3px solid var(--coral);
}

/* Hero banner */
.hero-banner {
  position: relative;
  overflow: hidden;
  background:
    linear-gradient(125deg, #042f2e 0%, #0f766e 38%, #0891b2 72%, #f97316 130%);
  color: #f8fafc;
  padding: 1.55rem 1.7rem;
  border-radius: var(--radius);
  margin-bottom: 1.35rem;
  box-shadow: var(--shadow);
  border: 1px solid rgba(255,255,255,0.12);
  animation: heroIn 0.55s ease-out both;
}
.hero-banner::after {
  content: "";
  position: absolute;
  inset: auto -20% -55% auto;
  width: 280px;
  height: 280px;
  background: radial-gradient(circle, rgba(253, 224, 71, 0.35), transparent 68%);
  pointer-events: none;
}
.hero-banner h1 {
  position: relative;
  margin: 0;
  font-size: 1.85rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: #ffffff !important;
}
.hero-banner p {
  position: relative;
  margin: 0.45rem 0 0;
  color: #ccfbf1 !important;
  font-size: 1rem;
  font-weight: 500;
}

@keyframes heroIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Section titles */
.section-title {
  margin: 1rem 0 0.95rem;
  padding: 0.7rem 1rem;
  background: linear-gradient(100deg, #0f766e 0%, #0891b2 55%, #ea580c 160%);
  color: #ffffff !important;
  border-radius: 12px;
  font-size: 1.12rem;
  font-weight: 800;
  letter-spacing: -0.015em;
  border: 1px solid rgba(255,255,255,0.18);
  box-shadow: 0 6px 18px rgba(13, 148, 136, 0.28);
  animation: titleIn 0.4s ease-out both;
}
@keyframes titleIn {
  from { opacity: 0; transform: translateX(-6px); }
  to { opacity: 1; transform: translateX(0); }
}

section[data-testid="stMain"] .section-title,
section[data-testid="stMain"] .section-title *,
section[data-testid="stMain"] .hero-banner,
section[data-testid="stMain"] .hero-banner h1,
section[data-testid="stMain"] .hero-banner p,
section[data-testid="stMain"] .wf-step-pending,
section[data-testid="stMain"] .wf-step-pending *,
section[data-testid="stMain"] .wf-step-done,
section[data-testid="stMain"] .wf-step-done * {
  color: #ffffff !important;
}
section[data-testid="stMain"] .hero-banner p {
  color: #ccfbf1 !important;
}
section[data-testid="stMain"] .wf-step-done,
section[data-testid="stMain"] .wf-step-done * {
  color: #ecfdf5 !important;
}

/* Metrics */
div[data-testid="stMetric"] {
  background: linear-gradient(180deg, #ffffff 0%, #f0fdfa 100%);
  border: 1px solid rgba(13, 148, 136, 0.28);
  border-top: 3px solid var(--teal);
  border-radius: 14px;
  padding: 0.9rem 1rem;
  box-shadow: 0 8px 20px rgba(13, 148, 136, 0.10);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}
div[data-testid="stMetric"]:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 24px rgba(249, 115, 22, 0.14);
  border-top-color: var(--coral);
}
div[data-testid="stMetric"] label {
  color: var(--teal-deep) !important;
  font-weight: 700 !important;
  letter-spacing: 0.04em !important;
  text-transform: uppercase !important;
  font-size: 0.72rem !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
  color: var(--ink) !important;
  font-family: var(--mono) !important;
  font-weight: 600 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricDelta"] svg {
  display: inline !important;
}

/* Buttons */
.stButton > button {
  border-radius: 11px !important;
  font-weight: 700 !important;
  letter-spacing: 0.01em;
  border: none !important;
  transition: transform 0.15s ease, filter 0.15s ease !important;
}
.stButton > button[kind="primary"],
.stButton > button[data-testid="baseButton-primary"] {
  background: linear-gradient(135deg, #0d9488 0%, #0891b2 55%, #ea580c 140%) !important;
  color: #ffffff !important;
  box-shadow: 0 8px 18px rgba(8, 145, 178, 0.28) !important;
}
.stButton > button[kind="secondary"],
.stButton > button[data-testid="baseButton-secondary"] {
  background: #fff7ed !important;
  color: #9a3412 !important;
  border: 1px solid #fdba74 !important;
}
.stButton > button:hover {
  transform: translateY(-1px);
  filter: brightness(1.05);
}

/* Inputs / forms */
section[data-testid="stMain"] div[data-baseweb="input"] > div,
section[data-testid="stMain"] div[data-baseweb="select"] > div,
section[data-testid="stMain"] textarea {
  background-color: #ffffff !important;
  border-color: rgba(13, 148, 136, 0.35) !important;
  border-radius: 10px !important;
}
section[data-testid="stMain"] div[data-baseweb="input"]:focus-within > div,
section[data-testid="stMain"] div[data-baseweb="select"]:focus-within > div {
  border-color: var(--coral) !important;
  box-shadow: 0 0 0 2px rgba(249, 115, 22, 0.18) !important;
}

/* Dataframes */
div[data-testid="stDataFrame"],
div[data-testid="stTable"] {
  border: 1px solid rgba(13, 148, 136, 0.22);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 6px 16px rgba(15, 23, 42, 0.06);
  background: #ffffff;
}

/* Expanders */
div[data-testid="stExpander"] {
  background: linear-gradient(180deg, #ffffff, #ecfeff);
  border: 1px solid rgba(8, 145, 178, 0.25) !important;
  border-radius: 12px !important;
  box-shadow: 0 4px 14px rgba(8, 145, 178, 0.08);
}
div[data-testid="stExpander"] summary {
  font-weight: 700 !important;
  color: var(--teal-deep) !important;
}

/* Dividers */
hr {
  border: none !important;
  height: 2px !important;
  background: linear-gradient(90deg, transparent, #0d9488, #f97316, transparent) !important;
  opacity: 0.55;
  margin: 1.2rem 0 !important;
}

/* Tabs if used */
button[data-baseweb="tab"] {
  font-weight: 700 !important;
  color: var(--muted) !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
  color: var(--teal-deep) !important;
}

/* Workflow step cards */
.wf-step {
  border-radius: 12px;
  padding: 0.9rem 0.65rem;
  text-align: center;
  font-weight: 700;
  font-size: 0.9rem;
  line-height: 1.25;
  min-height: 3.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 16px rgba(15, 23, 42, 0.12);
  transition: transform 0.18s ease;
}
.wf-step:hover {
  transform: translateY(-2px);
}
.wf-step-pending {
  background: linear-gradient(145deg, #155e75, #0e7490);
  color: #ffffff;
  border: 1px solid rgba(255,255,255,0.18);
}
.wf-step-done {
  background: linear-gradient(145deg, #15803d, #0d9488);
  color: #ecfdf5;
  border: 1px solid rgba(255,255,255,0.2);
}
.wf-step-done::before {
  content: "✓ ";
  font-weight: 800;
}

/* Alerts / status boxes */
div[data-testid="stAlert"] {
  border-radius: 12px !important;
  border-width: 1px !important;
  border-style: solid !important;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
}
div[data-testid="stAlert"][kind="info"] {
  background: linear-gradient(90deg, #ecfeff, #e0f2fe) !important;
  color: #0e7490 !important;
  border-color: #22d3ee !important;
}
div[data-testid="stAlert"][kind="success"] {
  background: linear-gradient(90deg, #ecfdf5, #d1fae5) !important;
  color: #166534 !important;
  border-color: #4ade80 !important;
}
div[data-testid="stAlert"][kind="warning"] {
  background: linear-gradient(90deg, #fff7ed, #ffedd5) !important;
  color: #9a3412 !important;
  border-color: #fb923c !important;
}
div[data-testid="stAlert"][kind="error"] {
  background: linear-gradient(90deg, #fff1f2, #ffe4e6) !important;
  color: #9f1239 !important;
  border-color: #fb7185 !important;
}

/* Forms */
div[data-testid="stForm"] {
  background: linear-gradient(180deg, rgba(255,255,255,0.92), rgba(240, 253, 250, 0.92));
  border: 1px solid rgba(13, 148, 136, 0.22);
  border-radius: 14px;
  padding: 0.75rem 0.9rem 0.4rem;
  box-shadow: 0 8px 22px rgba(13, 148, 136, 0.08);
}

/* Plotly charts sit cleanly on the colorful page */
div[data-testid="stPlotlyChart"] {
  background: rgba(255,255,255,0.78);
  border: 1px solid rgba(8, 145, 178, 0.18);
  border-radius: 14px;
  padding: 0.35rem;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06);
}

/* Download / file widgets */
section[data-testid="stMain"] .stDownloadButton > button {
  background: linear-gradient(135deg, #f97316, #ea580c) !important;
  color: white !important;
  border: none !important;
  font-weight: 700 !important;
}

/* Theme toggle chip (sidebar) */
.theme-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.28rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.02em;
  background: rgba(255, 255, 255, 0.12);
  color: #ccfbf1 !important;
  border: 1px solid rgba(255, 255, 255, 0.22);
  margin: 0.15rem 0 0.45rem;
}
</style>
"""

DARK_MODE_CSS = """
<style>
/* Dark mode — slate / teal night theme */
:root {
  --ink: #e2e8f0;
  --ink-soft: #cbd5e1;
  --muted: #94a3b8;
  --paper: #0f172a;
  --panel: #1e293b;
  --teal: #2dd4bf;
  --teal-deep: #5eead4;
  --cyan: #38bdf8;
  --sky: #7dd3fc;
  --coral: #fb923c;
  --amber: #fbbf24;
  --rose: #fb7185;
  --lime: #4ade80;
  --mint: #134e4a;
  --sand: #431407;
  --line: rgba(148, 163, 184, 0.18);
  --shadow: 0 12px 32px rgba(2, 6, 23, 0.45);
}

.stApp {
  color: var(--ink);
  background:
    radial-gradient(1100px 520px at 10% -12%, rgba(45, 212, 191, 0.16), transparent 55%),
    radial-gradient(900px 480px at 95% 0%, rgba(251, 146, 60, 0.14), transparent 52%),
    radial-gradient(700px 420px at 50% 110%, rgba(56, 189, 248, 0.10), transparent 55%),
    linear-gradient(165deg, #020617 0%, #0f172a 45%, #042f2e 100%) !important;
  background-attachment: fixed;
}

header[data-testid="stHeader"] {
  background: rgba(2, 6, 23, 0.55) !important;
  backdrop-filter: blur(8px);
}

section[data-testid="stMain"],
section.main,
div[data-testid="stAppViewContainer"] > .main {
  color: var(--ink) !important;
  background: transparent !important;
}
section[data-testid="stMain"] .block-container {
  background: transparent !important;
}

section[data-testid="stSidebar"] {
  background:
    linear-gradient(180deg, #020617 0%, #042f2e 55%, #0f172a 100%) !important;
  border-right: 3px solid #fb923c !important;
}

/* Metrics */
div[data-testid="stMetric"] {
  background: linear-gradient(180deg, #1e293b 0%, #0f172a 100%) !important;
  border: 1px solid rgba(45, 212, 191, 0.28) !important;
  border-top: 3px solid #2dd4bf !important;
  box-shadow: 0 10px 24px rgba(2, 6, 23, 0.35) !important;
}
div[data-testid="stMetric"] label {
  color: #5eead4 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
  color: #f8fafc !important;
}

/* Inputs */
section[data-testid="stMain"] div[data-baseweb="input"] > div,
section[data-testid="stMain"] div[data-baseweb="select"] > div,
section[data-testid="stMain"] textarea,
section[data-testid="stMain"] [data-baseweb="base-input"],
section[data-testid="stMain"] input,
section[data-testid="stMain"] [data-testid="stNumberInput"] input {
  background-color: #1e293b !important;
  color: #e2e8f0 !important;
  border-color: rgba(45, 212, 191, 0.35) !important;
}
section[data-testid="stMain"] div[data-baseweb="select"] span,
section[data-testid="stMain"] [data-baseweb="select"] * {
  color: #e2e8f0 !important;
}

/* Dataframes / tables */
div[data-testid="stDataFrame"],
div[data-testid="stTable"] {
  border: 1px solid rgba(45, 212, 191, 0.22) !important;
  box-shadow: 0 8px 20px rgba(2, 6, 23, 0.35) !important;
  background: #1e293b !important;
}

/* Expanders / forms */
div[data-testid="stExpander"] {
  background: linear-gradient(180deg, #1e293b, #0f172a) !important;
  border: 1px solid rgba(56, 189, 248, 0.25) !important;
  box-shadow: 0 6px 16px rgba(2, 6, 23, 0.3) !important;
}
div[data-testid="stExpander"] summary {
  color: #5eead4 !important;
}
div[data-testid="stForm"] {
  background: linear-gradient(180deg, rgba(30,41,59,0.95), rgba(15,23,42,0.95)) !important;
  border: 1px solid rgba(45, 212, 191, 0.22) !important;
  box-shadow: 0 8px 22px rgba(2, 6, 23, 0.35) !important;
}

/* Buttons */
.stButton > button[kind="secondary"],
.stButton > button[data-testid="baseButton-secondary"] {
  background: #431407 !important;
  color: #ffedd5 !important;
  border: 1px solid #fb923c !important;
}

/* Tabs */
button[data-baseweb="tab"] {
  color: #94a3b8 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
  color: #5eead4 !important;
}

/* Alerts */
div[data-testid="stAlert"][kind="info"] {
  background: linear-gradient(90deg, #164e63, #0c4a6e) !important;
  color: #e0f2fe !important;
  border-color: #22d3ee !important;
}
div[data-testid="stAlert"][kind="success"] {
  background: linear-gradient(90deg, #14532d, #064e3b) !important;
  color: #dcfce7 !important;
  border-color: #4ade80 !important;
}
div[data-testid="stAlert"][kind="warning"] {
  background: linear-gradient(90deg, #7c2d12, #431407) !important;
  color: #ffedd5 !important;
  border-color: #fb923c !important;
}
div[data-testid="stAlert"][kind="error"] {
  background: linear-gradient(90deg, #881337, #4c0519) !important;
  color: #ffe4e6 !important;
  border-color: #fb7185 !important;
}

/* Plotly chart frame */
div[data-testid="stPlotlyChart"] {
  background: rgba(30, 41, 59, 0.78) !important;
  border: 1px solid rgba(45, 212, 191, 0.22) !important;
  box-shadow: 0 10px 24px rgba(2, 6, 23, 0.35) !important;
}

/* Sliders / checkbox / radio labels stay readable */
section[data-testid="stMain"] [data-testid="stWidgetLabel"],
section[data-testid="stMain"] [data-testid="stWidgetLabel"] p,
section[data-testid="stMain"] .stMarkdown,
section[data-testid="stMain"] [data-testid="stMarkdownContainer"] p {
  color: var(--ink-soft) !important;
}

.theme-chip {
  background: rgba(45, 212, 191, 0.16);
  color: #99f6e4 !important;
  border: 1px solid rgba(45, 212, 191, 0.35);
}
</style>
"""

THEME_KEY = "dark_mode"


def ensure_theme_state() -> None:
    if THEME_KEY not in st.session_state:
        st.session_state[THEME_KEY] = False


def is_dark_mode() -> bool:
    ensure_theme_state()
    return bool(st.session_state.get(THEME_KEY, False))


def render_theme_toggle() -> None:
    """Sidebar control to switch light/dark appearance."""
    ensure_theme_state()
    st.toggle(
        "Dark mode",
        key=THEME_KEY,
        help="Switch dashboard colors for low-light viewing",
    )
    mode = "Dark" if st.session_state.get(THEME_KEY) else "Light"
    st.markdown(
        f'<div class="theme-chip">{mode} theme</div>',
        unsafe_allow_html=True,
    )


def inject_styles() -> None:
    ensure_theme_state()
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    if is_dark_mode():
        st.markdown(DARK_MODE_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="hero-banner"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def step_card(label: str, *, done: bool = False) -> None:
    """High-contrast workflow progress chip."""
    css = "wf-step wf-step-done" if done else "wf-step wf-step-pending"
    st.markdown(f'<div class="{css}">{label}</div>', unsafe_allow_html=True)


def section_title(text: str) -> None:
    """High-contrast section heading for light app backgrounds."""
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def fmt_money(value: float | None, currency: str = "$") -> str:
    if value is None:
        return "-"
    return f"{currency}{value:,.2f}"


def fmt_pct(value: float | None) -> str:
    if value is None:
        return "-"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"
