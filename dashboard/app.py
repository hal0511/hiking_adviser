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
from data.query import add_mountain, delete_mountain, fetch_and_store_weather, get_mountains, get_tomorrow_summary
from utils.geo import sort_by_distance

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP],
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
    # 2重円構成のため、ハロー層（text なし）と塗り層（text あり）どちらも来る
    point = click_data["points"][0]
    return point.get("text") or dash.no_update


@app.callback(
    Output("selected-mountain", "data", allow_duplicate=True),
    Input({"type": "mountain-item", "index": dash.ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_from_list(_n_clicks: list):
    """山リストのアイテムクリックで山を選択する"""
    if ctx.triggered_id is None:
        return dash.no_update
    return ctx.triggered_id["index"]


@app.callback(
    Output("watched-mountains-dropdown", "options"),
    Input("mountains-refresh", "data"),
)
def update_dropdown_options(_refresh):
    """山が追加されたらドロップダウンの選択肢を更新する"""
    mountains = get_mountains()
    return [{"label": m["mountain_name"], "value": m["mountain_name"]} for m in mountains]


@app.callback(
    Output("map-graph", "figure"),
    Output("mountain-list", "children"),
    Input("selected-mountain", "data"),
    Input("mountains-refresh", "data"),
    Input("watched-mountains-dropdown", "value"),
)
def update_map_and_list(selected_name: str | None, _refresh, watched: list | None) -> tuple:
    """選択山・フィルター・山追加のいずれかで地図と山リストを更新する"""
    all_mountains = get_mountains()

    # 地図は常に全山をプロット（watched に応じて色分け）
    fig = create_map_figure(all_mountains, selected_name, watched)

    # リストはドロップダウンで選択した山のみ
    mountains = [m for m in all_mountains if m["mountain_name"] in watched] if watched else all_mountains
    sorted_mountains = (
        sort_by_distance(mountains, selected_name) if selected_name
        else mountains[:5]
    )
    list_items = _build_list_items(sorted_mountains, selected_name)
    return fig, list_items


@app.callback(
    Output("tomorrow-summary-cards", "children"),
    Input("watched-mountains-dropdown", "value"),
    Input("mountains-refresh", "data"),
)
def update_tomorrow_cards(watched: list | None, _refresh):
    """ドロップダウンで選択中の山の明日サマリーカードを生成する"""
    all_mountains = get_mountains()
    mountains = [m for m in all_mountains if m["mountain_name"] in watched] if watched else all_mountains
    if not mountains:
        return []

    names = [m["mountain_name"] for m in mountains]
    summaries = get_tomorrow_summary(names)
    if not summaries:
        return []

    return dbc.Row(
        [dbc.Col(_make_summary_card(s), xs=12, sm=6, lg=4, className="mb-2") for s in summaries],
        className="g-2",
    )


def _make_summary_card(s: dict) -> dbc.Card:
    """1山分のサマリーカードを生成する"""
    wind     = s["windspeed_max"]  or 0
    prob     = s["precip_prob_max"] or 0
    snow     = s["snowfall_total"] or 0
    temp_min = s["temp_min"]
    temp_max = s["temp_max"]

    # 風速でカードの色を決める
    if wind >= 20:
        border = "danger"
        wind_color = "#e63946"
    elif wind >= 15:
        border = "warning"
        wind_color = "#f4a261"
    else:
        border = "success"
        wind_color = "#40916c"

    prob_color = "#0077b6" if prob >= 50 else "#6c757d"
    snow_color = "#0077b6" if snow >= 5  else "#6c757d"

    def _val(value, unit, color):
        return html.Span([
            html.Strong(str(value), style={"color": color, "fontSize": "15px"}),
            html.Span(unit, style={"fontSize": "11px", "color": "#6c757d", "marginLeft": "2px"}),
        ])

    return dbc.Card(
        dbc.CardBody(
            [
                html.Div(
                    [
                        html.Span(s["mountain_name"], className="fw-bold", style={"fontSize": "13px"}),
                        html.Span(" 明日", style={"fontSize": "11px", "color": "#6c757d"}),
                    ],
                    className="mb-2",
                ),
                dbc.Row([
                    dbc.Col([
                        html.Div("気温", style={"fontSize": "10px", "color": "#6c757d"}),
                        html.Div([
                            _val(temp_min, "℃", "#0077b6"),
                            html.Span(" / ", style={"color": "#adb5bd"}),
                            _val(temp_max, "℃", "#e63946"),
                        ]),
                    ], width=6),
                    dbc.Col([
                        html.Div("最大風速", style={"fontSize": "10px", "color": "#6c757d"}),
                        _val(wind, "m/s", wind_color),
                    ], width=6),
                ], className="mb-1"),
                dbc.Row([
                    dbc.Col([
                        html.Div("降水確率", style={"fontSize": "10px", "color": "#6c757d"}),
                        _val(int(prob), "%", prob_color),
                    ], width=6),
                    dbc.Col([
                        html.Div("降雪量", style={"fontSize": "10px", "color": "#6c757d"}),
                        _val(snow, "cm", snow_color),
                    ], width=6),
                ]),
            ],
            style={"padding": "10px"},
        ),
        color=border,
        outline=True,
        style={"fontSize": "13px"},
    )


@app.callback(
    Output("weather-chart", "figure"),
    Input("selected-mountain", "data"),
    Input("granularity-radio", "value"),
    Input("metric-primary", "value"),
    Input("metric-secondary", "value"),
    Input("date-range-slider", "value"),
    Input("mountains-refresh", "data"),
    Input("watched-mountains-dropdown", "value"),
)
def update_chart(
    selected_name: str | None,
    granularity: str,
    metric_primary: str,
    metric_secondary: str,
    date_range: list,
    _refresh,
    watched: list | None,
):
    """選択山・粒度・指標・期間・フィルターが変わったら天気グラフを更新する"""
    all_mountains = get_mountains()
    if not all_mountains:
        return dash.no_update

    mountains = [m for m in all_mountains if m["mountain_name"] in watched] if watched else all_mountains
    if not mountains:
        return dash.no_update

    if not selected_name or selected_name not in [m["mountain_name"] for m in mountains]:
        selected_name = mountains[0]["mountain_name"]

    sorted_mountains = sort_by_distance(mountains, selected_name)
    mountain_names   = [m["mountain_name"] for m in sorted_mountains]

    past_days   = abs(date_range[0]) if date_range else 3
    future_days = date_range[1]      if date_range else 7

    from data.query import get_weather_data
    df = get_weather_data(mountain_names, int(granularity), past_days, future_days)
    return create_weather_figure(df, sorted_mountains, metric_primary, metric_secondary)


# =============================================================================
# モーダル: 山の追加
# =============================================================================

@app.callback(
    Output("add-modal", "is_open"),
    Output("mountains-refresh", "data"),
    Output("modal-error", "children"),
    Output("modal-name", "value"),
    Output("modal-lat", "value"),
    Output("modal-lon", "value"),
    Output("modal-elevation", "value"),
    Input("open-modal-btn", "n_clicks"),
    Input("modal-cancel-btn", "n_clicks"),
    Input("modal-submit-btn", "n_clicks"),
    State("add-modal", "is_open"),
    State("modal-name", "value"),
    State("modal-lat", "value"),
    State("modal-lon", "value"),
    State("modal-elevation", "value"),
    State("mountains-refresh", "data"),
    prevent_initial_call=True,
)
def handle_modal(
    open_n, cancel_n, submit_n,
    is_open,
    name, lat, lon, elevation,
    refresh_count,
):
    """
    モーダルの開閉と山の追加処理をまとめて扱う。

    ctx.triggered_id でどのボタンが押されたかを判定するのがポイント。
    Output が多いので戻り値はタプルで順番に対応させる。
    """
    triggered = ctx.triggered_id

    # 「山を追加」ボタン → モーダルを開く
    if triggered == "open-modal-btn":
        return True, dash.no_update, "", None, None, None, None

    # キャンセル → 閉じる
    if triggered == "modal-cancel-btn":
        return False, dash.no_update, "", None, None, None, None

    # 「追加する」ボタン → バリデーション → DB保存 → 天気取得
    if triggered == "modal-submit-btn":
        # --- バリデーション ---
        if not name or not name.strip():
            return True, dash.no_update, "山名を入力してください", name, lat, lon, elevation

        if lat is None or not (20 <= lat <= 46):
            return True, dash.no_update, "緯度は 20〜46 の範囲で入力してください（日本国内）", name, lat, lon, elevation

        if lon is None or not (122 <= lon <= 154):
            return True, dash.no_update, "経度は 122〜154 の範囲で入力してください（日本国内）", name, lat, lon, elevation

        if elevation is None or not (0 <= elevation <= 9000):
            return True, dash.no_update, "標高は 0〜9000m の範囲で入力してください", name, lat, lon, elevation

        # --- DB保存 + 天気データ取得 ---
        try:
            add_mountain(name.strip(), float(lat), float(lon), int(elevation))
            n_records = fetch_and_store_weather(name.strip(), float(lat), float(lon), int(elevation))
            logger.info("added mountain '%s', fetched %d weather records", name.strip(), n_records)
        except Exception as e:
            logger.error("failed to add mountain: %s", e)
            return True, dash.no_update, f"エラーが発生しました: {e}", name, lat, lon, elevation

        # 成功 → モーダルを閉じ、mountains-refresh をインクリメントして地図・リストを再描画
        return False, (refresh_count or 0) + 1, "", None, None, None, None

    return is_open, dash.no_update, "", name, lat, lon, elevation


# =============================================================================
# ヘルパー
# =============================================================================

def _build_list_items(sorted_mountains: list[dict], selected_name: str | None) -> list:
    """山リストのListGroupItemを生成する（チェックボックス＋選択クリック）"""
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
                    # 削除用チェックボックス
                    dbc.Col(
                        dbc.Checkbox(
                            id={"type": "mountain-check", "index": m["mountain_name"]},
                            value=False,
                        ),
                        width="auto",
                        className="pe-0",
                    ),
                    # 山名（クリックでグラフ選択）
                    dbc.Col(
                        html.Div(
                            m["mountain_name"],
                            id={"type": "mountain-item", "index": m["mountain_name"]},
                            n_clicks=0,
                            className="fw-semibold" if is_selected else "",
                            style={"cursor": "pointer"},
                        ),
                    ),
                    # 距離・標高
                    dbc.Col(
                        [
                            html.Small(distance_text, className="text-muted"),
                            html.Small(f'  {m["elevation"]}m', className="text-muted ms-2"),
                        ],
                        className="text-end",
                        width="auto",
                    ),
                ], align="center"),
                active=is_selected,
                style={"fontSize": "13px"},
            )
        )
    return items


@app.callback(
    Output("mountains-refresh", "data", allow_duplicate=True),
    Input("unregister-btn", "n_clicks"),
    State({"type": "mountain-check", "index": dash.ALL}, "value"),
    State({"type": "mountain-check", "index": dash.ALL}, "id"),
    State("mountains-refresh", "data"),
    prevent_initial_call=True,
)
def unregister_mountains(n_clicks, check_values: list, check_ids: list, refresh_count):
    """チェックされた山を一括削除する"""
    if not n_clicks:
        return dash.no_update

    targets = [
        id_dict["index"]
        for id_dict, checked in zip(check_ids, check_values)
        if checked
    ]
    if not targets:
        return dash.no_update

    for name in targets:
        try:
            delete_mountain(name)
            logger.info("deleted mountain: %s", name)
        except Exception as e:
            logger.error("failed to delete mountain '%s': %s", name, e)

    return (refresh_count or 0) + 1


if __name__ == "__main__":
    logger.info("ダッシュボード起動: http://localhost:8050")
    app.run(host="0.0.0.0", port=8050, debug=True)
