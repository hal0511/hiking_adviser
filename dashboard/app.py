# =============================================================================
# dashboard/app.py
# エントリーポイント。指揮者の役割。
#
# 設計方針:
#   - app.pyは「何をするか」だけを書く
#   - レイアウト定義はlayout.pyに、グラフ生成はcomponents/に委譲
#   - コールバックはここに集約（Dashの慣習）
# =============================================================================

import logging

import dash
import dash_bootstrap_components as dbc
from dash import Input, Output, State, ctx, dcc, html

from components.chart import create_weather_figure
from components.layout import create_layout
from components.map import create_map_figure
from data.query import get_mountains, get_weather_data
from utils.geo import sort_by_distance

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
    # パターンマッチングコールバックのために必要
    suppress_callback_exceptions=True,
)
app.layout = create_layout()


# =============================================================================
# コールバック
# =============================================================================

@app.callback(
    Output("selected-mountain", "data"),
    Input("map-graph", "clickData"),
    prevent_initial_call=True,
)
def select_from_map(click_data: dict):
    """地図クリックで山を選択する"""
    if click_data is None:
        return dash.no_update
    return click_data["points"][0]["text"]


@app.callback(
    Output("selected-mountain", "data", allow_duplicate=True),
    Input({"type": "mountain-item", "index": dash.ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_from_list(_n_clicks: list):
    """山リストのアイテムクリックで山を選択する"""
    # ctx.triggered_id はパターンマッチングコールバックでdictになる
    if ctx.triggered_id is None:
        return dash.no_update
    return ctx.triggered_id["index"]


@app.callback(
    Output("map-graph", "figure"),
    Output("mountain-list", "children"),
    Input("selected-mountain", "data"),
)
def update_map_and_list(selected_name: str | None) -> tuple:
    """選択山が変わったら地図ハイライトと山リストを更新する"""
    mountains = get_mountains()
    fig = create_map_figure(mountains, selected_name)

    sorted_mountains = (
        sort_by_distance(mountains, selected_name) if selected_name
        else mountains[:5]
    )
    list_items = _build_list_items(sorted_mountains, selected_name)
    return fig, list_items


@app.callback(
    Output("weather-chart", "figure"),
    Input("selected-mountain", "data"),
    Input("granularity-radio", "value"),
    Input("metric-radio", "value"),
)
def update_chart(selected_name: str | None, granularity: str, metric: str):
    """選択山・粒度・表示項目が変わったら天気グラフを更新する"""
    mountains = get_mountains()
    if not mountains:
        return dash.no_update

    if not selected_name:
        selected_name = mountains[0]["mountain_name"]

    sorted_mountains = sort_by_distance(mountains, selected_name)
    mountain_names   = [m["mountain_name"] for m in sorted_mountains]

    df = get_weather_data(mountain_names, int(granularity))
    return create_weather_figure(df, sorted_mountains, metric)


# =============================================================================
# ヘルパー
# =============================================================================

def _build_list_items(sorted_mountains: list[dict], selected_name: str | None) -> list:
    """山リストのListGroupItemを生成する"""
    items = []
    for m in sorted_mountains:
        is_selected = (m["mountain_name"] == selected_name)
        distance_text = (
            "選択中"
            if is_selected
            else f'{m.get("distance_km", 0):.1f} km'
        )
        items.append(
            dbc.ListGroupItem(
                dbc.Row([
                    dbc.Col(m["mountain_name"], className="fw-semibold" if is_selected else ""),
                    dbc.Col(
                        [
                            html.Small(distance_text, className="text-muted"),
                            html.Small(
                                f'  {m["elevation"]}m',
                                className="text-muted ms-2",
                            ),
                        ],
                        className="text-end",
                    ),
                ]),
                id={"type": "mountain-item", "index": m["mountain_name"]},
                active=is_selected,
                action=True,
                style={"cursor": "pointer"},
            )
        )
    return items


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8050, debug=True)
