# =============================================================================
# dashboard/components/chart.py
# 天気推移グラフ。RのfacetWrap相当。
#
# make_subplotsで山の数だけ行を作り、shared_xaxes=Trueで全山のX軸を揃える。
# secondary_y=True で各サブプロットに左右2軸を持たせる。
#
# メトリクス:
#   temperature : 最高/最低の塗りつぶし + 平均線
#   snowfall    : 降雪量の棒グラフ
#   windspeed   : 風速線 + 危険ライン + 風向矢印オーバーレイ
#   precip_prob : 降水確率エリア折れ線
#   cloudcover  : 低中高層別積み上げエリア
# =============================================================================

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# テーマカラー
COLOR_WIND_LINE    = "#40916c"
COLOR_WIND_ARROW   = "#74c69d"
COLOR_WIND_DANGER  = "#e63946"
COLOR_SNOW_BAR     = "#48cae4"
COLOR_TEMP_HIGH    = "rgba(230,57,70,0.8)"
COLOR_TEMP_LOW     = "rgba(0,119,182,0.8)"
COLOR_TEMP_AVG     = "rgba(0,0,0,0.5)"
COLOR_TEMP_FILL    = "rgba(230,57,70,0.07)"
COLOR_PRECIP_LINE  = "#0077b6"
COLOR_PRECIP_FILL  = "rgba(0,119,182,0.12)"
COLOR_CLOUD_HIGH   = "rgba(173,216,230,0.5)"
COLOR_CLOUD_MID    = "rgba(100,160,200,0.55)"
COLOR_CLOUD_LOW    = "rgba(50,100,150,0.65)"
COLOR_GRID         = "rgba(0,0,0,0.06)"
COLOR_VLINE        = "rgba(0,0,0,0.2)"
COLOR_BG           = "#ffffff"

# メトリクスごとのY軸ラベル
_YAXIS_LABEL = {
    "temperature": "℃",
    "snowfall":    "cm",
    "windspeed":   "m/s",
    "precip_prob": "%",
    "cloudcover":  "%",
}


def create_weather_figure(
    df: pd.DataFrame,
    sorted_mountains: list[dict],
    metric_primary: str,
    metric_secondary: str = "none",
) -> go.Figure:
    """
    Args:
        df:               get_weather_dataの返却DataFrame
        sorted_mountains: sort_by_distanceで並べた山リスト
        metric_primary:   左Y軸の指標
        metric_secondary: 右Y軸の指標（"none" なら単軸）
    """
    mountain_names = [m["mountain_name"] for m in sorted_mountains]
    n = len(mountain_names)
    use_secondary = (metric_secondary != "none")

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

    # secondary_y=True で各行に左右2軸を用意する
    fig = make_subplots(
        rows=n,
        cols=1,
        shared_xaxes=True,
        subplot_titles=subplot_titles,
        vertical_spacing=0.08,
        specs=[[{"secondary_y": True}]] * n,
    )

    now = pd.Timestamp.now(tz="UTC")

    for i, mountain in enumerate(sorted_mountains, start=1):
        name = mountain["mountain_name"]
        mdf  = df[df["mountain_name"] == name].sort_values("time_bucket")

        if mdf.empty:
            continue

        # 第1軸（左）
        _add_traces(fig, mdf, metric_primary, row=i,
                    secondary_y=False, show_legend=(i == 1))

        # 第2軸（右）
        if use_secondary:
            _add_traces(fig, mdf, metric_secondary, row=i,
                        secondary_y=True, show_legend=(i == 1),
                        legend_suffix="（右軸）")

        # 現在時刻の縦線
        fig.add_vline(
            x=now.isoformat(),
            line_dash="dot",
            line_color=COLOR_VLINE,
            row=i, col=1,
        )

    _apply_layout(fig, n, metric_primary, metric_secondary)
    return fig


# -----------------------------------------------------------------------------
# 内部ヘルパー
# -----------------------------------------------------------------------------

def _add_traces(
    fig: go.Figure,
    mdf: pd.DataFrame,
    metric: str,
    row: int,
    secondary_y: bool,
    show_legend: bool,
    legend_suffix: str = "",
) -> None:
    """メトリクスに応じてトレースを追加する"""

    def _label(name):
        return name + legend_suffix

    def _add(trace):
        fig.add_trace(trace, row=row, col=1, secondary_y=secondary_y)

    def _yaxis(label):
        fig.update_yaxes(title_text=label, row=row, col=1, secondary_y=secondary_y)

    if metric == "temperature":
        _add(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temp_max"],
            name=_label("最高気温"), legendgroup=f"temp_max{legend_suffix}",
            line=dict(color=COLOR_TEMP_HIGH, width=1),
            showlegend=show_legend,
        ))
        _add(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temp_min"],
            name=_label("最低気温"), legendgroup=f"temp_min{legend_suffix}",
            fill="tonexty", fillcolor=COLOR_TEMP_FILL,
            line=dict(color=COLOR_TEMP_LOW, width=1),
            showlegend=show_legend,
        ))
        _add(go.Scatter(
            x=mdf["time_bucket"], y=mdf["temperature_2m"],
            name=_label("平均気温"), legendgroup=f"temp_avg{legend_suffix}",
            line=dict(color=COLOR_TEMP_AVG, width=2, dash="dot"),
            showlegend=show_legend,
        ))
        _yaxis("℃")

    elif metric == "snowfall":
        _add(go.Bar(
            x=mdf["time_bucket"], y=mdf["snowfall"],
            name=_label("降雪量"), legendgroup=f"snowfall{legend_suffix}",
            marker_color=COLOR_SNOW_BAR,
            showlegend=show_legend,
        ))
        _yaxis("cm")

    elif metric == "windspeed":
        _add(go.Scatter(
            x=mdf["time_bucket"], y=mdf["windspeed_10m"],
            name=_label("風速"), legendgroup=f"windspeed{legend_suffix}",
            line=dict(color=COLOR_WIND_LINE, width=2),
            showlegend=show_legend,
        ))
        fig.add_hline(
            y=15, line_dash="dash", line_color=COLOR_WIND_DANGER,
            annotation_text=" 15m/s",
            annotation_font_color=COLOR_WIND_DANGER,
            annotation_font_size=10,
            row=row, col=1,
        )
        # 風向矢印（間引き）
        arrow_df = mdf.dropna(subset=["winddirection_10m"])
        if not arrow_df.empty:
            if len(arrow_df) > 24:
                step = max(1, len(arrow_df) // 24)
                arrow_df = arrow_df.iloc[::step]
            _add(go.Scatter(
                x=arrow_df["time_bucket"], y=arrow_df["windspeed_10m"],
                mode="markers",
                marker=dict(
                    symbol="arrow", size=12,
                    color=COLOR_WIND_ARROW,
                    line=dict(color="#1b4332", width=0.5),
                    angle=arrow_df["winddirection_10m"].tolist(),
                    angleref="up",
                ),
                name=_label("風向"), legendgroup=f"winddir{legend_suffix}",
                showlegend=show_legend,
                hovertemplate="風速: %{y:.1f} m/s<br>風向: %{customdata:.0f}°<extra></extra>",
                customdata=arrow_df["winddirection_10m"].tolist(),
            ))
        _yaxis("m/s")

    elif metric == "precip_prob":
        prob_df = mdf.dropna(subset=["precipitation_probability"])
        if not prob_df.empty:
            _add(go.Scatter(
                x=prob_df["time_bucket"], y=prob_df["precipitation_probability"],
                name=_label("降水確率"), legendgroup=f"precip_prob{legend_suffix}",
                fill="tozeroy", fillcolor=COLOR_PRECIP_FILL,
                line=dict(color=COLOR_PRECIP_LINE, width=2),
                showlegend=show_legend,
            ))
        fig.update_yaxes(title_text="%", range=[0, 100],
                         row=row, col=1, secondary_y=secondary_y)

    elif metric == "cloudcover":
        # stackgroup はサブプロット行ごとにユニークな名前にする
        group = f"cloud_row{row}{'_sec' if secondary_y else ''}"
        for col_name, label, color in [
            ("cloudcover_high", "高層雲", COLOR_CLOUD_HIGH),
            ("cloudcover_mid",  "中層雲", COLOR_CLOUD_MID),
            ("cloudcover_low",  "低層雲", COLOR_CLOUD_LOW),
        ]:
            cloud_df = mdf.dropna(subset=[col_name])
            if cloud_df.empty:
                continue
            _add(go.Scatter(
                x=cloud_df["time_bucket"], y=cloud_df[col_name],
                name=_label(label), legendgroup=f"{col_name}{legend_suffix}",
                stackgroup=group,
                fillcolor=color,
                line=dict(width=0),
                showlegend=show_legend,
            ))
        fig.update_yaxes(title_text="%", range=[0, 300],
                         row=row, col=1, secondary_y=secondary_y)


def _apply_layout(
    fig: go.Figure,
    n: int,
    metric_primary: str,
    metric_secondary: str,
) -> None:
    fig.update_layout(
        height=max(180 * n, 280),
        margin=dict(l=60, r=60, t=40, b=40),
        plot_bgcolor=COLOR_BG,
        paper_bgcolor=COLOR_BG,
        legend=dict(orientation="h", y=1.02, x=1, xanchor="right"),
        barmode="overlay",
    )
    fig.update_xaxes(showgrid=True, gridcolor=COLOR_GRID)
    fig.update_yaxes(showgrid=True, gridcolor=COLOR_GRID)
