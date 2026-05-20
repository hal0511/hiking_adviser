# =============================================================================
# dashboard/components/layout.py
# ページ全体のレイアウト定義。
#
# app.pyを薄く保つためにレイアウトをここに切り出す。
# DBへの初期アクセスもここで行い、初期状態のマップと山リストを生成する。
#
# レイアウト構成:
#   左パネル (col-4): 地図 → 山リスト → 山追加ボタン
#   右パネル (col-8): コントロール → 天気グラフ
#   モーダル: 山追加フォーム
# =============================================================================

import dash_bootstrap_components as dbc
from dash import dcc, html

from components.map import create_map_figure
from data.query import get_mountains

# 指標の選択肢（第1軸・第2軸で共通）
_METRIC_OPTIONS = [
    {"label": "気温",       "value": "temperature"},
    {"label": "降雪量",     "value": "snowfall"},
    {"label": "風速・風向", "value": "windspeed"},
    {"label": "降水確率",   "value": "precip_prob"},
    {"label": "雲量",       "value": "cloudcover"},
]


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
            # State管理: 選択中の山名を保持する Store。
            # コールバック間でデータを共有するための dcc.Store はお作法。
            # ---------------------------------------------------------------
            dcc.Store(id="selected-mountain", data=selected_name),
            # 山の追加/削除があったときにコールバックをトリガーするカウンター
            dcc.Store(id="mountains-refresh", data=0),

            # ---------------------------------------------------------------
            # ヘッダー
            # ---------------------------------------------------------------
            dbc.Row(
                dbc.Col(
                    html.Div(
                        [
                            html.H4("登山天気ダッシュボード", className="mb-0"),
                            html.P("山岳気象 · 予報 · 安全確認", className="subtitle mb-0"),
                        ],
                        className="app-header",
                    )
                )
            ),

            # ---------------------------------------------------------------
            # メインコンテンツ: 左パネル + 右パネル
            # ---------------------------------------------------------------
            dbc.Row(
                [
                    # ===============================================================
                    # 左パネル: 地図 + 山リスト + 山追加ボタン
                    # ===============================================================
                    dbc.Col(
                        html.Div(
                            [
                                # 山追加ボタン
                                dbc.Button(
                                    "+ 山を追加",
                                    id="open-modal-btn",
                                    className="btn-add-mountain",
                                    n_clicks=0,
                                    style={"marginBottom": "8px"},
                                ),

                                # グラフ表示対象フィルター（追加ボタンの下・地図の上）
                                html.Div("グラフを表示する山", className="mountain-list-label"),
                                dcc.Dropdown(
                                    id="watched-mountains-dropdown",
                                    options=[
                                        {"label": m["mountain_name"], "value": m["mountain_name"]}
                                        for m in mountains
                                    ],
                                    value=[m["mountain_name"] for m in mountains],
                                    multi=True,
                                    placeholder="未選択で全山表示",
                                    style={"fontSize": "13px"},
                                    className="mb-2",
                                ),

                                # 地図（全山プロット）
                                dcc.Graph(
                                    id="map-graph",
                                    figure=create_map_figure(mountains, selected_name),
                                    config={"scrollZoom": True, "displayModeBar": False},
                                ),

                                html.Hr(style={"margin": "8px 0", "borderColor": "#b7e4c7"}),

                                # 山リストヘッダー
                                html.Div("登録山（距離順）", className="mountain-list-label"),

                                # スクロール可能な山リスト（チェックボックス付き）
                                html.Div(
                                    dbc.ListGroup(id="mountain-list", flush=True),
                                    className="mountain-scroll",
                                ),

                                # 登録解除ボタン
                                dbc.Button(
                                    "登録解除",
                                    id="unregister-btn",
                                    color="danger",
                                    outline=True,
                                    size="sm",
                                    style={"width": "100%", "marginTop": "8px", "fontSize": "13px"},
                                    n_clicks=0,
                                ),
                            ],
                            className="side-panel",
                        ),
                        width=4,
                    ),

                    # ===============================================================
                    # 右パネル: コントロール + 天気グラフ
                    # ===============================================================
                    dbc.Col(
                        html.Div(
                            [
                                # 明日のサマリーカード（フィルターより上）
                                html.Div(id="tomorrow-summary-cards", className="mb-2"),

                                # コントロール行
                                html.Div(
                                    [
                                        dbc.Row(
                                            [
                                                # 第1軸
                                                dbc.Col(
                                                    [
                                                        html.Span("第1軸（左）", className="fw-semibold me-2", style={"fontSize": "13px"}),
                                                        dcc.Dropdown(
                                                            id="metric-primary",
                                                            options=_METRIC_OPTIONS,
                                                            value="temperature",
                                                            clearable=False,
                                                            style={"width": "140px", "fontSize": "13px"},
                                                        ),
                                                    ],
                                                    width="auto",
                                                    className="d-flex align-items-center",
                                                ),
                                                # 第2軸
                                                dbc.Col(
                                                    [
                                                        html.Span("第2軸（右）", className="fw-semibold me-2 ms-3", style={"fontSize": "13px"}),
                                                        dcc.Dropdown(
                                                            id="metric-secondary",
                                                            options=[{"label": "なし", "value": "none"}] + _METRIC_OPTIONS,
                                                            value="none",
                                                            clearable=False,
                                                            style={"width": "140px", "fontSize": "13px"},
                                                        ),
                                                    ],
                                                    width="auto",
                                                    className="d-flex align-items-center",
                                                ),
                                                # 粒度
                                                dbc.Col(
                                                    [
                                                        html.Span("粒度", className="fw-semibold me-2 ms-3", style={"fontSize": "13px"}),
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
                                            ],
                                            className="mb-2",
                                        ),
                                        # 期間スライダー
                                        dbc.Row(
                                            dbc.Col(
                                                [
                                                    html.Span("表示期間", className="fw-semibold me-3", style={"fontSize": "13px"}),
                                                    dcc.RangeSlider(
                                                        id="date-range-slider",
                                                        min=-7,
                                                        max=7,
                                                        step=1,
                                                        value=[-3, 7],
                                                        marks={
                                                            -7: {"label": "7日前"},
                                                            -3: {"label": "3日前"},
                                                             0: {"label": "今日", "style": {"color": "#1b4332", "fontWeight": "bold"}},
                                                             3: {"label": "3日後"},
                                                             7: {"label": "7日後"},
                                                        },
                                                        tooltip={"placement": "bottom", "always_visible": False},
                                                    ),
                                                ],
                                                className="d-flex align-items-center",
                                            ),
                                        ),
                                    ],
                                    className="controls-bar",
                                ),

                                # 天気グラフ
                                dcc.Graph(
                                    id="weather-chart",
                                    config={"displayModeBar": False},
                                ),
                            ],
                            className="main-panel",
                        ),
                        width=8,
                    ),
                ],
                className="g-3",  # Bootstrap gap-3
            ),

            # ---------------------------------------------------------------
            # モーダル: 山追加フォーム
            # ---------------------------------------------------------------
            dbc.Modal(
                [
                    dbc.ModalHeader(
                        dbc.ModalTitle("山を追加"),
                        className="modal-header",
                        close_button=True,
                    ),
                    dbc.ModalBody(
                        [
                            html.P(
                                "緯度・経度はGoogle マップで場所を右クリックすると確認できます。",
                                className="text-muted",
                                style={"fontSize": "13px"},
                            ),
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("山名", html_for="modal-name"),
                                    dbc.Input(
                                        id="modal-name",
                                        placeholder="例: 北岳",
                                        type="text",
                                    ),
                                ]),
                            ], className="mb-3"),
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("緯度", html_for="modal-lat"),
                                    dbc.Input(
                                        id="modal-lat",
                                        placeholder="例: 35.674",
                                        type="number",
                                        step="any",
                                    ),
                                ]),
                                dbc.Col([
                                    dbc.Label("経度", html_for="modal-lon"),
                                    dbc.Input(
                                        id="modal-lon",
                                        placeholder="例: 138.237",
                                        type="number",
                                        step="any",
                                    ),
                                ]),
                            ], className="mb-3"),
                            dbc.Row([
                                dbc.Col([
                                    dbc.Label("標高 (m)", html_for="modal-elevation"),
                                    dbc.Input(
                                        id="modal-elevation",
                                        placeholder="例: 3193",
                                        type="number",
                                        min=0,
                                        max=9000,
                                    ),
                                ], width=6),
                            ], className="mb-2"),
                            # エラーメッセージ表示領域
                            html.Div(id="modal-error", className="modal-error"),
                        ]
                    ),
                    dbc.ModalFooter(
                        [
                            dbc.Button(
                                "キャンセル",
                                id="modal-cancel-btn",
                                color="secondary",
                                outline=True,
                                className="me-2",
                            ),
                            dbc.Button(
                                "追加する",
                                id="modal-submit-btn",
                                color="primary",
                                style={"backgroundColor": "#0077b6", "borderColor": "#023e8a"},
                            ),
                        ]
                    ),
                ],
                id="add-modal",
                is_open=False,
                backdrop="static",  # モーダル外クリックで閉じない
            ),
        ],
        fluid=True,
        className="px-3 py-2",
    )
