"""Plotly charts of the dashboard. Black = what matters now, grey = context, red = limit or problem."""

import plotly.graph_objects as go
import streamlit as st

from .style import AMBER, INK, LINE, MUTED, RED, SOFT, STATUS_COLORS


def show(fig, height, key, **layout):
    options = {
        "margin": dict(l=4, r=4, t=8, b=4), "font": dict(family="Inter, Arial, sans-serif", size=12, color=MUTED),
        "plot_bgcolor": "white", "paper_bgcolor": "white", "hovermode": "x unified", "showlegend": False,
        "legend": dict(orientation="h", y=1.14, x=1, xanchor="right"),
    }
    fig.update_layout(height=height, **{**options, **layout})
    fig.update_xaxes(showgrid=False, linecolor=LINE, automargin=True)
    fig.update_yaxes(gridcolor="#F0EEEC", zeroline=False, automargin=True)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=key, theme=None)


def demand_activity(past, future):
    """Daily total of all series: recorded demand, then the forecast."""
    fig = go.Figure()
    fig.add_bar(x=past.index, y=past.values, name="Recorded demand", marker=dict(color=SOFT, cornerradius=4))
    fig.add_bar(x=future.index, y=future.values, name="Forecast", marker=dict(color=INK, cornerradius=4))
    show(fig, 330, "activity", bargap=0.3, showlegend=True, barmode="overlay")


def status_donut(counts):
    fig = go.Figure(go.Pie(labels=counts.index, values=counts.values, hole=0.74, sort=False, direction="clockwise",
                           marker=dict(colors=[STATUS_COLORS[s] for s in counts.index],
                                       line=dict(color="white", width=3)),
                           textinfo="none", hovertemplate="%{label}: %{value} series<extra></extra>"))
    fig.add_annotation(text=f"<b style='font-size:28px;color:{INK}'>{counts.sum()}</b><br>series", showarrow=False)
    show(fig, 190, "donut", hovermode="closest", margin=dict(l=0, r=0, t=0, b=0))


def forecast_chart(past, forecast, actual=None):
    """Historical against forecasted demand with the 90% band."""
    fig = go.Figure()
    fig.add_scatter(x=forecast.date, y=forecast.upper, mode="lines", line_width=0, showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=forecast.date, y=forecast.lower, mode="lines", line_width=0, fill="tonexty",
                    fillcolor="rgba(31,31,31,0.12)", name="90% interval", hoverinfo="skip")
    fig.add_scatter(x=past.date, y=past.demand, mode="lines", name="Recorded demand",
                    line=dict(color="#A5A09B", width=2))
    fig.add_scatter(x=forecast.date, y=forecast.forecast, mode="lines+markers", name="Forecast",
                    line=dict(color=INK, width=2.5), marker_size=6)
    if actual is not None and len(actual):
        fig.add_scatter(x=actual.date, y=actual.demand, mode="lines+markers", name="What really happened",
                        line=dict(color=AMBER, width=2, dash="dot"))
    show(fig, 360, "forecast", showlegend=True, yaxis=dict(title="Units per day", rangemode="tozero"))


def ranked_bars(names, values, best, key, unit=""):
    """Horizontal ranking with the winner in black."""
    fig = go.Figure(go.Bar(x=values, y=names, orientation="h", text=[f"{v:,.1f}{unit}" for v in values],
                           textposition="outside", cliponaxis=False, textfont_color=INK,
                           marker=dict(color=[INK if n == best else SOFT for n in names], cornerradius=5),
                           hovertemplate="%{y}: %{text}<extra></extra>"))
    fig.update_yaxes(ticksuffix="  ")
    show(fig, 46 * len(names) + 20, key, hovermode="closest", bargap=0.35, margin=dict(l=4, r=50, t=4, b=4),
         xaxis=dict(visible=False))


def signal(dates, values, limits, today, key, suffix=""):
    """One monitoring metric with its limits and a marker on the chosen day."""
    fig = go.Figure(go.Scatter(x=dates, y=values, mode="lines", line=dict(color=INK, width=2),
                               hovertemplate="%{y:.2f}" + suffix + "<extra></extra>"))
    for limit in limits:
        fig.add_hline(y=limit, line=dict(dash="dash", color=RED, width=1.5))
    fig.add_vline(x=today, line=dict(color="#A5A09B", width=1, dash="dot"))
    show(fig, 190, key, yaxis_ticksuffix=suffix)
