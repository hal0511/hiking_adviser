# =============================================================================
# dashboard/components/map.py
# 地図コンポーネント。
#
# OpenStreetMapタイルを使用（APIキー不要）。
# 選択山を赤・大きいマーカーで強調、それ以外は青・小さいマーカー。
# =============================================================================

import plotly.graph_objects as go


def create_map_figure(mountains: list[dict], selected_name: str | None) -> go.Figure:
    """
    山リストをマップ上にプロットする。

    Args:
        mountains:     全山リスト（latitude/longitude/mountain_name/elevationを持つdict）
        selected_name: 現在選択中の山名（Noneなら強調なし）
    """
    if not mountains:
        return go.Figure().update_layout(
            mapbox=dict(style="open-street-map", center=dict(lat=36.0, lon=138.3), zoom=7),
            margin=dict(l=0, r=0, t=0, b=0),
            height=350,
        )

    lats    = [m["latitude"]      for m in mountains]
    lons    = [m["longitude"]     for m in mountains]
    names   = [m["mountain_name"] for m in mountains]
    elevs   = [m["elevation"]     for m in mountains]

    colors = ["#e74c3c" if n == selected_name else "#3498db" for n in names]
    sizes  = [16        if n == selected_name else 10        for n in names]

    fig = go.Figure(go.Scattermapbox(
        lat=lats,
        lon=lons,
        mode="markers+text",
        marker=dict(size=sizes, color=colors),
        text=names,
        textposition="top right",
        hovertemplate="<b>%{text}</b><br>標高: %{customdata}m<extra></extra>",
        customdata=elevs,
    ))

    # 中心座標: 全山の重心
    center_lat = sum(lats) / len(lats)
    center_lon = sum(lons) / len(lons)

    fig.update_layout(
        mapbox=dict(
            style="open-street-map",
            center=dict(lat=center_lat, lon=center_lon),
            zoom=8,
        ),
        margin=dict(l=0, r=0, t=0, b=0),
        height=350,
        clickmode="event+select",
    )
    return fig
