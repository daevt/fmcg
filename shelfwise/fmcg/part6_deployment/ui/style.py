"""Look of the dashboard: colours, CSS and small HTML building blocks (cards, KPIs, badges)."""

from html import escape

import streamlit as st

INK, MUTED, SOFT, LINE = "#1F1F1F", "#77736F", "#D6D3D0", "#E6E3E0"
RED, AMBER, GREEN = "#B64342", "#E0A03A", "#3E7D5A"
STATUS_COLORS = {"Shelf empty": RED, "Empty before delivery": AMBER, "Lasts until delivery": "#8E8A86",
                 "Lasts over a week": SOFT}

LOGO = f"""<svg width="30" height="30" viewBox="0 0 30 30" role="img" aria-label="Shelfwise logo">
<rect width="30" height="30" rx="8" fill="{INK}"/><path d="M7 13.5h16M7 22.5h16" stroke="#fff" stroke-width="2"
stroke-linecap="round"/><rect x="9" y="8" width="4" height="4" rx="1" fill="#fff"/><rect x="15" y="6.5" width="5"
height="5.5" rx="1" fill="#fff"/><rect x="9" y="16.5" width="6" height="4.5" rx="1" fill="#fff"/></svg>"""

CSS = f"""<style>
[data-testid="stMainBlockContainer"] {{ padding: 2.2rem 2.2rem 3rem; max-width: 1360px; }}
[data-testid="stApp"] {{ background: #F5F4F3; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMarkdownContainer"] {{ margin-bottom: 0; }}
[data-testid="stSidebarHeader"] {{ height: 2.6rem; }}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: .35rem; }}
[data-testid="stAppDeployButton"] {{ display: none; }}
[data-testid="stSidebarUserContent"] {{ padding-top: 0; }}
[data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] {{ padding: .55rem .75rem; border-radius: .6rem; }}
[data-testid="stSidebar"] .st-key-active a {{ background: #fff !important; box-shadow: 0 1px 3px rgba(0,0,0,.07); }}
[class*="st-key-card"] {{ background: #fff; border-radius: 14px; padding: 1.1rem 1.2rem;
    box-shadow: 0 1px 3px rgba(31,31,31,.07); }}
.brand {{ display: flex; align-items: center; gap: .6rem; font-size: 1.2rem; font-weight: 700;
    margin: 0 0 1rem .2rem; }}
.eyebrow {{ color: {MUTED}; font-size: .85rem; }}
.title {{ font-size: 1.75rem; font-weight: 600; letter-spacing: -.02em; line-height: 1.25; }}
.subtitle {{ color: {MUTED}; font-size: .92rem; margin-top: .15rem; }}
.card-title {{ font-weight: 600; font-size: 1rem; }}
.card-note {{ color: {MUTED}; font-size: .82rem; font-weight: 400; }}
.kpi {{ background: #fff; border-radius: 14px; padding: 1rem 1.15rem; box-shadow: 0 1px 3px rgba(31,31,31,.07);
    min-height: 128px; }}
.kpi-label {{ font-size: .86rem; font-weight: 500; }}
.kpi-row {{ display: flex; justify-content: space-between; align-items: flex-end; margin-top: .55rem; }}
.kpi-value {{ font-size: 1.75rem; font-weight: 600; letter-spacing: -.02em; line-height: 1.15; }}
.kpi-note {{ color: {MUTED}; font-size: .8rem; margin-top: .35rem; }}
.ticks {{ display: flex; gap: 2px; }}
.ticks i {{ width: 3px; height: 22px; border-radius: 2px; background: {LINE}; }}
.legend {{ display: flex; align-items: center; gap: .6rem; font-size: .86rem; padding: .36rem 0; }}
.legend b {{ margin-left: auto; font-weight: 600; }}
.legend span.share {{ color: {MUTED}; width: 2.6rem; text-align: right; }}
.dot {{ width: 10px; height: 10px; border-radius: 50%; flex: none; }}
.item {{ display: flex; align-items: center; gap: .7rem; padding: .55rem 0; border-top: 1px solid {LINE}; }}
.item:first-of-type {{ border-top: 0; }}
.item .main {{ font-size: .88rem; font-weight: 500; }}
.item .right {{ margin-left: auto; text-align: right; font-size: .88rem; font-weight: 600; }}
.gantt {{ font-size: .8rem; }}
.gantt .line {{ display: grid; grid-template-columns: 128px 1fr; align-items: center; height: 40px; }}
.gantt .track {{ position: relative; height: 40px; border-left: 1px solid {LINE};
    background-image: linear-gradient(to right, {LINE} 1px, transparent 1px); background-size: 12.5% 100%; }}
.gantt .bar {{ position: absolute; top: 9px; height: 22px; border-radius: 6px; padding: 0 .45rem; line-height: 22px;
    font-size: .74rem; white-space: nowrap; overflow: hidden; }}
.gantt .days {{ display: grid; grid-template-columns: repeat(8, 1fr); color: {MUTED}; }}
.gantt .days div {{ padding-left: .3rem; }}
.badge {{ display: inline-flex; align-items: center; gap: .4rem; font-size: .8rem; padding: .2rem .6rem;
    border-radius: 99px; background: #F1EFED; }}
.steps {{ display: flex; align-items: stretch; gap: .5rem; flex-wrap: wrap; }}
.steps div.step {{ flex: 1; min-width: 118px; background: #F5F4F3; border-radius: 10px; padding: .7rem .8rem; }}
.steps div.step.final {{ background: {INK}; color: #fff; }}
.steps div.step.final .card-note {{ color: #CFCBC7; }}
.steps .sign {{ align-self: center; color: {MUTED}; font-weight: 600; }}
.steps b {{ font-size: 1.25rem; font-weight: 600; }}
</style>"""


def html(text):
    st.markdown(text, unsafe_allow_html=True)


def card(key):
    """White rounded panel. The key links it to the CSS above."""
    return st.container(key=f"card_{key}", height="stretch")


def card_title(title, note=""):
    html(f'<div class="card-title">{escape(title)}</div><div class="card-note">{escape(note)}</div>')


def ticks(share, color=INK, count=16):
    """Small gauge: the filled ticks show a share between 0 and 1."""
    filled = round(max(0, min(1, share)) * count)
    return '<div class="ticks">' + "".join(
        f'<i style="background:{color}"></i>' if i < filled else "<i></i>" for i in range(count)) + "</div>"


def kpi(label, value, note, share=None, color=INK):
    gauge = ticks(share, color) if share is not None else ""
    html(f'<div class="kpi"><div class="kpi-label">{escape(label)}</div><div class="kpi-row">'
         f'<div class="kpi-value">{escape(value)}</div>{gauge}</div><div class="kpi-note">{escape(note)}</div></div>')


def dot(color):
    return f'<span class="dot" style="background:{color}"></span>'


def badge(text, color):
    return f'<span class="badge">{dot(color)}{escape(text)}</span>'


def item(title, note, value, value_note="", color=None):
    """One line of a list: dot, two lines of text on the left, a number on the right."""
    return (f'<div class="item">{dot(color) if color else ""}<div><div class="main">{escape(title)}</div>'
            f'<div class="card-note">{escape(note)}</div></div><div class="right">{escape(value)}'
            f'<div class="card-note">{escape(value_note)}</div></div></div>')
