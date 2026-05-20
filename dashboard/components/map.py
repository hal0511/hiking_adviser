# =============================================================================
# dashboard/components/map.py
# 地図コンポーネント。
#
# OpenStreetMapタイルを使用（APIキー不要）。
#
# マーカーは2重円で描画する（ハロー効果）。
# opacityはトレース単位でしか設定できないため、
# 状態ごとにトレースを分けて透明度を制御する。
#
# 状態と描画仕様:
#   selected  （クリック選択中）→ 赤、不透明
#   watched   （ドロップダウン選択中）→ オレンジ、不透明
#   default   （非選択）→ グレー、半透明
# =============================================================================

import plotly.graph_objects as go

# 色定義
COLOR_SELECTED = "#e63946"
COLOR_WATCHED  = "#f4a261"
COLOR_DEFAULT  = "#9e9e9e"
COLOR_HALO     = "#ffffff"

# サイズ定義
_SIZE_SELECTED = 16
_SIZE_NORMAL   = 10
_HALO_PADDING  = 7

# 透明度定義
_OPACITY_ACTIVE  = 0.90   # selected / watched
_OPACITY_DEFAULT = 0.45   # 非選択
_HALO_ACTIVE     = 0.70
_HALO_DEFAULT    = 0.40


def create_map_figure(
    mountains: list[dict],
    selected_name: str | None,
    watched: list[str] | None = None,
) -> go.Figure:
    """
    全山をマップ上にプロットする（状態別トレース、2重円ハロー効果）。
    """
    if not mountains:
        return go.Figure().update_layout(
            mapbox=dict(style="open-street-map", center=dict(lat=36.0, lon=138.3), zoom=7),
            margin=dict(l=0, r=0, t=0, b=0),
            height=320,
        )

    watched_set = set(watched) if watched else {m["mountain_name"] for m in mountains}

    # 状態別に山を振り分ける
    groups = {"selected": [], "watched": [], "default": []}
    for m in mountains:
        name = m["mountain_name"]
        if name == selected_name:
            groups["selected"].append(m)
        elif name in watched_set:
            groups["watched"].append(m)
        else:
            groups["default"].append(m)

    traces = []
    for state, ms in groups.items():
        if not ms:
            continue

        lats  = [m["latitude"]      for m in ms]
        lons  = [m["longitude"]     for m in ms]
        names = [m["mountain_name"] for m in ms]
        elevs = [m["elevation"]     for m in ms]

        is_selected_group = (state == "selected")
        fill_color   = COLOR_SELECTED if is_selected_group else (COLOR_WATCHED if state == "watched" else COLOR_DEFAULT)
        fill_size    = _SIZE_SELECTED if is_selected_group else _SIZE_NORMAL
        halo_size    = fill_size + _HALO_PADDING
        fill_opacity = _OPACITY_ACTIVE  if state != "default" else _OPACITY_DEFAULT
        halo_opacity = _HALO_ACTIVE     if state != "default" else _HALO_DEFAULT

        # ハロー層（枠線代わり）
        traces.append(go.Scattermapbox(
            lat=lats, lon=lons,
            mode="markers",
            marker=dict(size=halo_size, color=COLOR_HALO, opacity=halo_opacity),
            hoverinfo="skip",
            showlegend=False,
        ))

        # 塗り層（ホバー・クリック担当）
        traces.append(go.Scattermapbox(
            lat=lats, lon=lons,
            mode="markers+text",
            marker=dict(size=fill_size, color=fill_color, opacity=fill_opacity),
            text=names,
            textposition="top right",
            textfont=dict(size=11, color="#1b4332"),
            hovertemplate="<b>%{text}</b><br>標高: %{customdata}m<extra></extra>",
            customdata=elevs,
            showlegend=False,
        ))

    fig = go.Figure(data=traces)

    # 選択山があればその山を中心に、なければ全山の重心
    selected = next((m for m in mountains if m["mountain_name"] == selected_name), None)
    if selected:
        center_lat, center_lon = selected["latitude"], selected["longitude"]
    else:
        lats_all = [m["latitude"]  for m in mountains]
        lons_all = [m["longitude"] for m in mountains]
        center_lat = sum(lats_all) / len(lats_all)
        center_lon = sum(lons_all) / len(lons_all)

    fig.update_layout(
        mapbox=dict(
            style="open-street-map",
            center=dict(lat=center_lat, lon=center_lon),
            zoom=8,
        ),
        margin=dict(l=0, r=0, t=0, b=0),
        height=320,
        clickmode="event+select",
    )
    return fig
