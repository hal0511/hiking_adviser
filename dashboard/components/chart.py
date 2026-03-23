# =============================================================================
# dashboard/components/chart.py
# 天気推移グラフ。RのfacetWrap相当。
#
# make_subplotsで山の数だけ行を作り、shared_xaxes=Trueで
# 全山のX軸（時間軸）を揃えて比較しやすくする。
#
# メトリクス切替:
#   temperature : 最高/最低の塗りつぶし + 平均線
#   snowfall    : 降雪量の棒グラフ
#   windspeed   : 風速線 + 15m/s危険ライン
# =============================================================================

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def create_weather_figure(
    df: pd.DataFrame,
    sorted_mountains: list[dict],
    metric: str,
) -> go.Figure:
    """
    Args:
        df:               get_weather_dataの返却DataFrame
        sorted_mountains: sort_by_distanceで並べた山リスト（上から表示順）
        metric:           "temperature" | "snowfall" | "windspeed"
    """
    mountain_names = [m["mountain_name"] for m in sorted_mountains]
    n = len(mountain_names)

    if df.empty or n == 0:
        return go.Figure().update_layout(
            title=dict(text="データなし", x=0.5),
            height=400,
        )

    subplot_titles = [
        m["mountain_name"] if m["distance_km"] == 0
        else f'{m["mountain_name"]}  ({m["distance_km"]:.1f}km)'
        for m in sorted_mountains
    ]

    fig = make_subplots(
        rows=n,
        cols=1,
        shared_xaxes=True,
        subplot_titles=subplot_titles,
        vertical_spacing=0.08,
    )

    now = pd.Timestamp.now(tz="UTC")

    for i, mountain in enumerate(sorted_mountains, start=1):
        name = mountain["mountain_name"]
        mdf = df[df["mountain_name"] == name].sort_values("time_bucket")

        if mdf.empty:
            continue

        _add_traces(fig, mdf, metric, row=i, show_legend=(i == 1))

        # 現在時刻の縦線（予報/実績の境界）
        fig.add_vline(
            x=now.isoformat(),
            line_dash="dot",
            line_color="rgba(0,0,0,0.25)",
            row=i,
            col=1,
        )

    _apply_layout(fig, n, metric)
    return fig


# -----------------------------------------------------------------------------
# 内部ヘルパー
# -----------------------------------------------------------------------------

def _add_traces(
    fig: go.Figure,
    mdf: pd.DataFrame,
    metric: str,
    row: int,
    show_legend: bool,
) -> None:
    """メトリクスに応じてトレースを追加する"""
    if metric == "temperature":
        # 最高/最低の帯塗りつぶし
        fig.add_trace(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temp_max"],
            name="最高気温", legendgroup="temp_max",
            line=dict(color="rgba(231,76,60,0.8)", width=1),
            showlegend=show_legend,
        ), row=row, col=1)
        fig.add_trace(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temp_min"],
            name="最低気温", legendgroup="temp_min",
            fill="tonexty",
            fillcolor="rgba(231,76,60,0.08)",
            line=dict(color="rgba(52,152,219,0.8)", width=1),
            showlegend=show_legend,
        ), row=row, col=1)
        # 平均気温
        fig.add_trace(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temperature_2m"],
            name="平均気温", legendgroup="temp_avg",
            line=dict(color="rgba(0,0,0,0.55)", width=2, dash="dot"),
            showlegend=show_legend,
        ), row=row, col=1)
        fig.update_yaxes(title_text="℃", row=row, col=1)

    elif metric == "snowfall":
        fig.add_trace(go.Bar(
            x=mdf["time_bucket"], y=mdf["snowfall"],
            name="降雪量", legendgroup="snowfall",
            marker_color="rgba(100,149,237,0.7)",
            showlegend=show_legend,
        ), row=row, col=1)
        fig.update_yaxes(title_text="cm", row=row, col=1)

    elif metric == "windspeed":
        fig.add_trace(go.Scatter(
            x=mdf["time_bucket"], y=mdf["windspeed_10m"],
            name="風速", legendgroup="windspeed",
            line=dict(color="rgba(52,73,94,0.8)", width=2),
            showlegend=show_legend,
        ), row=row, col=1)
        # 15m/s 危険ライン
        fig.add_hline(
            y=15,
            line_dash="dash", line_color="rgba(231,76,60,0.5)",
            row=row, col=1,
        )
        fig.update_yaxes(title_text="m/s", row=row, col=1)


def _apply_layout(fig: go.Figure, n: int, metric: str) -> None:
    """共通レイアウト設定"""
    metric_label = {"temperature": "気温", "snowfall": "降雪量", "windspeed": "風速"}

    fig.update_layout(
        height=max(200 * n, 400),
        margin=dict(l=60, r=20, t=40, b=40),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right"),
        barmode="overlay",
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
    fig.update_yaxes(showgrid=True, gridcolor="rgba(0,0,0,0.06)")
