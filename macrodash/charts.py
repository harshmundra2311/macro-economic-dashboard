"""Plotly chart builders. One y-axis per chart, thin marks, recessive grid, hover on everything.

Palette = validated reference palette (light mode): categorical slots in fixed order.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

SERIES = ["#257de0", "#f47230", "#00b894"]   # slots 1-3 (max 3 series per chart)
INK, INK2 = "#191919", "#666666"
GRID, AXIS = "#e7e7e7", "#c2c2c2"
BAND = "rgba(37,125,224,0.07)"
REF = "#9c9c9c"
CRITICAL = "#dc3c3d"   # status colour: used only for panic levels (always with a text label)
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _layout(fig: go.Figure, height: int, unit: str, title: str | None, legend: bool, years: int | None):
    fig.update_layout(
        height=height, margin=dict(l=8, r=8, t=40 if title else 12, b=8),
        title=dict(text=title or "", font=dict(size=14, color=INK), x=0, xanchor="left"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family=FONT, size=12, color=INK2),
        hovermode="x unified", showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(color=INK2)),
        hoverlabel=dict(bgcolor="#ffffff", font=dict(color=INK, family=FONT), bordercolor=AXIS),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS,
                     showspikes=True, spikemode="across", spikethickness=1, spikecolor=AXIS, spikedash="solid")
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS, ticksuffix=_suffix(unit))
    if years:
        last = None
        for tr in fig.data:
            if len(tr.x):
                xmax = pd.Timestamp(max(tr.x))
                last = xmax if last is None or xmax > last else last
        if last is not None:
            fig.update_xaxes(range=[last - pd.DateOffset(years=years), last + pd.Timedelta(days=20)])
    return fig


def _suffix(unit: str) -> str:
    return {"%": "%", "pp": " pp", "% of GDP": "%"}.get(unit, "")


def _hover(unit: str) -> str:
    if unit in ("%", "% of GDP"):
        return "%{y:.2f}%"
    if unit == "pp":
        return "%{y:+.2f} pp"
    if unit == "$ bn":
        return "$%{y:,.1f} bn"
    if unit in ("$/bbl", "$/oz"):
        return "$%{y:,.1f}"
    if unit == "₹ per $":
        return "₹%{y:.2f}"
    return "%{y:,.1f}"


def _refs(fig: go.Figure, ind: dict):
    if ind.get("band"):
        lo, hi = ind["band"]
        fig.add_hrect(y0=lo, y1=hi, fillcolor=BAND, line_width=0, layer="below",
                      annotation_text=f"{lo}–{hi}% band", annotation_position="top left",
                      annotation_font=dict(size=10, color=INK2))
    for y in ind.get("ref_lines") or []:
        fig.add_hline(y=y, line=dict(color=REF if y != 0 else AXIS, width=1, dash="dot" if y != 0 else "solid"))
    if ind.get("panic_on", "value") == "value":
        for lv in ind.get("panic") or []:
            y = lv.get("above", lv.get("below"))
            fig.add_hline(y=y, line=dict(color=CRITICAL, width=1.5, dash="dash"),
                          annotation_text="🚨 panic level", annotation_position="bottom right",
                          annotation_font=dict(size=10, color=CRITICAL))


def indicator_chart(s: pd.Series, ind: dict, height: int = 300, years: int | None = 10,
                    title: str | None = None) -> go.Figure:
    unit, freq = ind.get("unit", ""), ind.get("freq", "M")
    fig = go.Figure()
    name = ind.get("name", "")
    if freq == "Q" and ind.get("kind") == "growth":
        fig.add_bar(x=s.index, y=s.values, name=name, marker_color=SERIES[0],
                    marker_line_width=0, hovertemplate=_hover(unit) + "<extra></extra>")
        fig.update_layout(bargap=0.25)
    else:
        fig.add_scatter(x=s.index, y=s.values, name=name, mode="lines",
                        line=dict(color=SERIES[0], width=2, shape="hv" if ind.get("step") else "linear"),
                        hovertemplate=_hover(unit) + "<extra></extra>")
        if len(s) and len(s) < 40:   # sparse series (e.g. snapshots): show the points too
            fig.update_traces(mode="lines+markers", marker=dict(size=8, line=dict(color="#fff", width=2)))
    _refs(fig, ind)
    if freq in ("D",) and not ind.get("step"):
        fig.update_xaxes(rangeselector=dict(
            buttons=[dict(count=6, label="6M", step="month", stepmode="backward"),
                     dict(count=1, label="1Y", step="year", stepmode="backward"),
                     dict(count=3, label="3Y", step="year", stepmode="backward"),
                     dict(count=5, label="5Y", step="year", stepmode="backward"),
                     dict(step="all", label="All")],
            bgcolor="#f3f3f3", activecolor="#cce3fd", font=dict(size=11)))
    return _layout(fig, height, unit, title, legend=False, years=years)


def compare_chart(series: dict[str, pd.Series], unit: str, height: int = 320, years: int | None = 10,
                  title: str | None = None, ref_lines: list | None = None, step: set | None = None) -> go.Figure:
    """Up to 3 series that share a unit (one axis). Legend + direct end labels."""
    fig = go.Figure()
    step = step or set()
    ends = []
    for i, (name, s) in enumerate(list(series.items())[:3]):
        s = s.dropna()
        if s.empty:
            continue
        fig.add_scatter(x=s.index, y=s.values, name=name, mode="lines",
                        line=dict(color=SERIES[i], width=2, shape="hv" if name in step else "linear"),
                        hovertemplate=f"{name}: {_hover(unit)}<extra></extra>")
        ends.append((s.iloc[-1], s.index[-1], name))
    # direct end labels, pushed apart so they never overlap (in pixels: ~14px per label)
    if ends:
        ys = [v for v, _, _ in ends]
        span = (max(ys) - min(ys)) or 1.0
        allv = pd.concat([s.dropna() for s in series.values() if len(s.dropna())])
        rng = float(allv.max() - allv.min()) or 1.0
        gap = rng * 14 / max(height - 80, 100)
        placed = []
        for v, x, name in sorted(ends):
            y = v if not placed or v - placed[-1] >= gap else placed[-1] + gap
            placed.append(y)
            fig.add_annotation(x=x, y=y, text=f" {name}", showarrow=False, xanchor="left",
                               font=dict(size=11, color=INK2))
    for y in ref_lines or []:
        fig.add_hline(y=y, line=dict(color=AXIS if y == 0 else REF, width=1, dash="solid" if y == 0 else "dot"))
    fig = _layout(fig, height, unit, title, legend=True, years=years)
    fig.update_layout(margin=dict(r=110))
    return fig


def relative_chart(rs: pd.Series, name: str, height: int = 280) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(x=rs.index, y=rs.values, mode="lines", name=name,
                    line=dict(color=SERIES[0], width=2),
                    hovertemplate="%{y:.1f}<extra>relative strength</extra>")
    fig.add_hline(y=100, line=dict(color=AXIS, width=1))
    fig = _layout(fig, height, "", None, legend=False, years=None)
    fig.update_yaxes(title=dict(text="Sector ÷ Nifty 50 (start = 100)", font=dict(size=11)))
    return fig


def yield_curve_chart(curves: dict[str, pd.Series], height: int = 340) -> go.Figure:
    """Government bond yield by maturity, for up to 3 dates."""
    fig = go.Figure()
    for i, (name, c) in enumerate(list(curves.items())[:3]):
        fig.add_scatter(x=list(c.index), y=list(c.values), name=name, mode="lines+markers",
                        line=dict(color=SERIES[i], width=2), marker=dict(size=8, line=dict(color="#fff", width=2)),
                        hovertemplate="%{x}-year: %{y:.2f}%<extra>" + name + "</extra>")
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=12, b=8), paper_bgcolor="#fff", plot_bgcolor="#fff",
                      font=dict(family=FONT, size=12, color=INK2), hovermode="closest",
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0))
    fig.update_xaxes(title="Years until the bond is repaid", type="log", tickvals=[0.25, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30],
                     ticktext=["3M", "6M", "1Y", "2Y", "3Y", "5Y", "7Y", "10Y", "15Y", "20Y", "30Y"],
                     showgrid=False, linecolor=AXIS)
    fig.update_yaxes(ticksuffix="%", gridcolor=GRID, zeroline=False)
    return fig


# ------------------------------------------------------------------ company charts
def _fy_label(d: pd.Timestamp, quarterly: bool) -> str:
    """Indian financial-year label: Sep 2026 -> 'Q2 FY27', Mar 2026 -> 'FY26'."""
    fy = d.year + (1 if d.month > 3 else 0)
    if not quarterly:
        return f"FY{fy % 100:02d}"
    q = {6: 1, 9: 2, 12: 3, 3: 4}.get(d.month, (d.month - 4) % 12 // 3 + 1)
    return f"Q{q} FY{fy % 100:02d}"


def company_bars(s: pd.Series, title: str, unit: str = "₹ cr", quarterly: bool = True,
                 height: int = 260, n: int = 8) -> go.Figure:
    s = s.dropna().sort_index().iloc[-n:]
    x = [_fy_label(d, quarterly) for d in s.index]
    fig = go.Figure(go.Bar(
        x=x, y=s.values, marker=dict(color=SERIES[0], cornerradius=4),
        hovertemplate=("₹%{y:,.0f} cr" if unit == "₹ cr" else _hover(unit)) + "<extra></extra>"))
    fig.update_layout(bargap=0.35)
    _layout(fig, height, "" if unit == "₹ cr" else unit, title, False, None)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(type="category", showspikes=False)
    if unit == "₹ cr":
        fig.update_yaxes(tickprefix="₹", tickformat="~s")
    if (s < 0).any():
        fig.add_hline(y=0, line=dict(color=AXIS, width=1))
    return fig


def company_line(series: dict[str, pd.Series], title: str, unit: str = "%", quarterly: bool = True,
                 height: int = 260, n: int = 8, panic: float | None = None) -> go.Figure:
    fig = go.Figure()
    for i, (name, s) in enumerate(list(series.items())[:3]):
        s = s.dropna().sort_index().iloc[-n:]
        fig.add_trace(go.Scatter(
            x=[_fy_label(d, quarterly) for d in s.index], y=s.values, name=name, mode="lines+markers",
            line=dict(color=SERIES[i], width=2), marker=dict(size=8, line=dict(color="#ffffff", width=2)),
            hovertemplate=f"{name}: {_hover(unit)}<extra></extra>"))
    _layout(fig, height, unit, title, len(series) > 1, None)
    fig.update_xaxes(type="category")
    if len(series) > 1:   # legend under the plot so it never collides with the title
        fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18, x=0), height=height + 30)
    if panic is not None:
        fig.add_hline(y=panic, line=dict(color=CRITICAL, width=1.5, dash="dash"),
                      annotation_text="🚨 panic level", annotation_position="top left",
                      annotation_font=dict(color=CRITICAL, size=11))
    return fig


def peer_bars(names: list[str], values: list[float | None], title: str, unit: str,
              highlight: str | None = None, median: float | None = None, height: int | None = None) -> go.Figure:
    """Horizontal bars of one KPI across the sector's companies (best at top is not implied: sorted by value)."""
    pairs = sorted([(n, v) for n, v in zip(names, values) if v is not None], key=lambda p: p[1])
    fmt = {"%": "%{x:.1f}%", "pp": "%{x:+.1f} pp", "x": "%{x:.1f}x"}.get(unit, "%{x:,.1f}")
    colors = [SERIES[1] if n == highlight else SERIES[0] for n, _ in pairs]
    fig = go.Figure(go.Bar(
        y=[n for n, _ in pairs], x=[v for _, v in pairs], orientation="h",
        marker=dict(color=colors, cornerradius=4),
        text=[(f"{v:.1f}" + ("%" if unit == "%" else "x" if unit == "x" else "")) for _, v in pairs],
        textposition="outside", textfont=dict(color=INK2, size=11), cliponaxis=False,
        hovertemplate="%{y}: " + fmt + "<extra></extra>"))
    _layout(fig, height or max(220, 28 * len(pairs) + 60), "", title, False, None)
    fig.update_layout(hovermode="closest", bargap=0.3, margin=dict(l=8, r=40, t=40, b=8))
    fig.update_xaxes(showgrid=True, gridcolor=GRID, showspikes=False, ticksuffix=_suffix(unit))
    fig.update_yaxes(showgrid=False, showspikes=False)
    if median is not None:
        fig.add_vline(x=median, line=dict(color=REF, width=1, dash="dot"),
                      annotation_text="sector median", annotation_position="top",
                      annotation_font=dict(color=INK2, size=11))
    if any(v < 0 for _, v in pairs):
        fig.add_vline(x=0, line=dict(color=AXIS, width=1))
    return fig
