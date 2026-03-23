# =============================================================================
# dashboard/components/layout.py
# ページ全体のレイアウト定義。
#
# app.pyを薄く保つためにレイアウトをここに切り出す。
# DBへの初期アクセスもここで行い、初期状態のマップと山リストを生成する。
# =============================================================================

import dash_bootstrap_components as dbc
from dash import dcc, html

from components.map import create_map_figure
from data.query import get_mountains


def create_layout() -> dbc.Container:
    """
    アプリ起動時に一度だけ呼ばれる。
    DBから山リストを取得して初期マップを描画する。
    """
    mountains = get_mountains()
    selected_name = mountains[0]["mountain_name"] if mountains else None

    return dbc.Container(
        [
            # ---------------------------------------------------------------
            # State管理: 選択中の山名を保持するStore。
            # コールバック間でデータを共有するためのdcc.Storeはお作法。
            # ---------------------------------------------------------------
            dcc.Store(id="selected-mountain", data=selected_name),

            # ヘッダー
            dbc.Row(
                dbc.Col(html.H4("登山アドバイザー", className="my-3 fw-bold")),
            ),

            # ---------------------------------------------------------------
            # 上段: 地図 + 山リスト
            # ---------------------------------------------------------------
            dbc.Row(
                [
                    dbc.Col(
                        dcc.Graph(
                            id="map-graph",
                            figure=create_map_figure(mountains, selected_name),
                            config={"scrollZoom": True},
                        ),
                        width=8,
                    ),
                    dbc.Col(
                        [
                            html.H6("登録山（距離順）", className="mb-2 fw-semibold"),
                            dbc.ListGroup(id="mountain-list", flush=True),
                        ],
                        width=4,
                        className="ps-3",
                    ),
                ],
                className="mb-3",
            ),

            # ---------------------------------------------------------------
            # コントロール: 粒度 + 表示項目
            # ---------------------------------------------------------------
            dbc.Row(
                [
                    dbc.Col(
                        [
                            html.Span("粒度", className="fw-semibold me-2"),
                            dbc.RadioItems(
                                id="granularity-radio",
                                options=[
                                    {"label": "1h",  "value": "1"},
                                    {"label": "3h",  "value": "3"},
                                    {"label": "6h",  "value": "6"},
                                    {"label": "12h", "value": "12"},
                                ],
                                value="3",
                                inline=True,
                            ),
                        ],
                        width="auto",
                        className="d-flex align-items-center",
                    ),
                    dbc.Col(
                        [
                            html.Span("表示項目", className="fw-semibold me-2"),
                            dbc.RadioItems(
                                id="metric-radio",
                                options=[
                                    {"label": "気温",   "value": "temperature"},
                                    {"label": "降雪量", "value": "snowfall"},
                                    {"label": "風速",   "value": "windspeed"},
                                ],
                                value="temperature",
                                inline=True,
                            ),
                        ],
                        width="auto",
                        className="d-flex align-items-center ms-4",
                    ),
                ],
                className="mb-3 py-2 border-top border-bottom",
            ),

            # ---------------------------------------------------------------
            # 下段: 天気推移グラフ（facet wrap）
            # ---------------------------------------------------------------
            dbc.Row(
                dbc.Col(
                    dcc.Graph(
                        id="weather-chart",
                        config={"displayModeBar": False},
                    ),
                )
            ),
        ],
        fluid=True,
        className="px-4",
    )
