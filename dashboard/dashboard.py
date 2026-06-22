import os
import sys
import logging
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import dash
from dash import dcc, html, Input, Output, dash_table
import dash_bootstrap_components as dbc
from sqlalchemy import text
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PROCESSED_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "processed")


def load_data():
    try:
        from etl.load import get_engine
        engine = get_engine()
        top = pd.read_sql("SELECT * FROM top_coins ORDER BY market_cap_rank", engine.connect())
        hist = pd.read_sql("SELECT * FROM coin_history ORDER BY coin_id, date", engine.connect())
        glob = pd.read_sql("SELECT * FROM global_stats ORDER BY fetched_at DESC LIMIT 1", engine.connect())
        trend = pd.read_sql("SELECT * FROM trending_coins ORDER BY fetched_at DESC", engine.connect())
        logger.info("Data loaded from PostgreSQL.")
        return top, hist, glob, trend
    except Exception as e:
        logger.warning(f"DB unavailable, falling back to CSV: {e}")
        top_path = os.path.join(PROCESSED_DIR, "top_coins_latest.csv")
        hist_path = os.path.join(PROCESSED_DIR, "coin_history_latest.csv")
        if os.path.exists(top_path):
            top = pd.read_csv(top_path)
            hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame()
            return top, hist, pd.DataFrame(), pd.DataFrame()
        raise RuntimeError("No data available. Please run the ETL pipeline first.")


top_df, hist_df, global_df, trend_df = load_data()

COIN_OPTIONS = [{"label": f"{r['name']} ({r['symbol'].upper()})", "value": r["id"]}
                for _, r in top_df.head(20).iterrows()]

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY, dbc.icons.FONT_AWESOME],
    title="Crypto Market Intelligence Dashboard",
)


def _prepare_table(df):
    t = df.copy()
    t["market_cap_fmt"] = t["market_cap"].apply(lambda x: format_large(x))
    t["volume_fmt"] = t["total_volume"].apply(lambda x: format_large(x))
    t["pct_change_1h"] = t["pct_change_1h"].round(2)
    t["pct_change_24h"] = t["pct_change_24h"].round(2)
    t["pct_change_7d"] = t["pct_change_7d"].round(2)
    t["volatility_24h"] = t["volatility_24h"].round(2)
    return t.to_dict("records")


def metric_card(title, value, delta=None, delta_color="success"):
    return dbc.Card([
        dbc.CardBody([
            html.P(title, className="text-muted mb-1", style={"fontSize": "12px"}),
            html.H4(value, className="mb-0 fw-bold"),
            html.Small(delta, className=f"text-{delta_color}") if delta else html.Span(),
        ])
    ], className="h-100 border-0", style={"background": "#1e2130"})


def format_large(n):
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "N/A"
    if n >= 1e12:
        return f"${n/1e12:.2f}T"
    if n >= 1e9:
        return f"${n/1e9:.2f}B"
    if n >= 1e6:
        return f"${n/1e6:.2f}M"
    return f"${n:,.2f}"


def format_pct(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "N/A"
    sign = "+" if v > 0 else ""
    return f"{sign}{v:.2f}%"


top1 = top_df.iloc[0]
total_mcap = top_df["market_cap"].sum()
total_vol = top_df["total_volume"].sum()
btc_dom = top_df.loc[top_df["id"] == "bitcoin", "market_cap"].values
btc_dom_pct = (btc_dom[0] / total_mcap * 100) if len(btc_dom) > 0 else 0

if not global_df.empty:
    g = global_df.iloc[0]
    active_cryptos = int(g.get("active_cryptocurrencies", len(top_df)))
    mcap_change = g.get("market_cap_change_24h_pct", None)
else:
    active_cryptos = len(top_df)
    mcap_change = None


app.layout = dbc.Container(fluid=True, style={"background": "#12141f", "minHeight": "100vh", "color": "#fff", "fontFamily": "Inter, sans-serif"}, children=[

    dbc.Row([
        dbc.Col([
            html.Div([
                html.I(className="fa fa-chart-line me-2", style={"color": "#00d4aa"}),
                html.Span("Crypto Market Intelligence", style={"fontSize": "22px", "fontWeight": "bold"}),
                html.Span(" | ETL Dashboard", style={"color": "#aaa", "fontSize": "14px", "marginLeft": "8px"}),
            ], className="d-flex align-items-center py-3"),
        ]),
        dbc.Col([
            html.P(f"Top 100 Cryptocurrencies · Live from CoinGecko",
                   className="text-muted text-end mt-3 mb-0", style={"fontSize": "12px"}),
        ]),
    ], className="border-bottom border-secondary mb-3"),

    dbc.Row([
        dbc.Col(metric_card("Total Market Cap", format_large(total_mcap),
                            format_pct(mcap_change) + " (24h)" if mcap_change else None,
                            "success" if mcap_change and mcap_change > 0 else "danger"), md=3),
        dbc.Col(metric_card("24h Trading Volume", format_large(total_vol)), md=3),
        dbc.Col(metric_card("BTC Dominance", f"{btc_dom_pct:.1f}%"), md=3),
        dbc.Col(metric_card("Active Cryptos", f"{active_cryptos:,}"), md=3),
    ], className="mb-4 g-3"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("📊 Market Cap Distribution — Top 15", className="fw-bold"),
                dbc.CardBody(dcc.Graph(id="pie-chart", config={"displayModeBar": False}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=5),

        dbc.Col([
            dbc.Card([
                dbc.CardHeader("📈 Top 10 — Market Cap vs 24h Volume", className="fw-bold"),
                dbc.CardBody(dcc.Graph(id="bar-chart", config={"displayModeBar": False}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=7),
    ], className="mb-4 g-3"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader([
                    "📉 Historical Price Chart — ",
                    dcc.Dropdown(
                        id="coin-selector",
                        options=COIN_OPTIONS,
                        value=COIN_OPTIONS[0]["value"],
                        clearable=False,
                        style={"width": "220px", "display": "inline-block", "marginLeft": "10px",
                               "color": "#000", "verticalAlign": "middle"},
                    )
                ], className="fw-bold d-flex align-items-center"),
                dbc.CardBody(dcc.Graph(id="history-chart", config={"displayModeBar": True}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=8),

        dbc.Col([
            dbc.Card([
                dbc.CardHeader("🔥 7-Day % Change Heatmap", className="fw-bold"),
                dbc.CardBody(dcc.Graph(id="heatmap", config={"displayModeBar": False}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=4),
    ], className="mb-4 g-3"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("💹 Price Change % — 1h / 24h / 7d (Top 20)", className="fw-bold"),
                dbc.CardBody(dcc.Graph(id="grouped-bar", config={"displayModeBar": False}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=7),

        dbc.Col([
            dbc.Card([
                dbc.CardHeader("⚡ Volatility vs Volume-to-MarketCap", className="fw-bold"),
                dbc.CardBody(dcc.Graph(id="scatter", config={"displayModeBar": False}))
            ], style={"background": "#1e2130", "border": "none"}),
        ], md=5),
    ], className="mb-4 g-3"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardHeader("📋 Full Market Data Table", className="fw-bold"),
                dbc.CardBody([
                    dash_table.DataTable(
                        id="data-table",
                        columns=[
                            {"name": "#", "id": "market_cap_rank"},
                            {"name": "Coin", "id": "name"},
                            {"name": "Symbol", "id": "symbol"},
                            {"name": "Price (USD)", "id": "current_price", "type": "numeric",
                             "format": dash_table.Format.Format(
                                 scheme=dash_table.Format.Scheme.fixed, precision=4)},
                            {"name": "Market Cap", "id": "market_cap_fmt"},
                            {"name": "Volume 24h", "id": "volume_fmt"},
                            {"name": "1h %", "id": "pct_change_1h"},
                            {"name": "24h %", "id": "pct_change_24h"},
                            {"name": "7d %", "id": "pct_change_7d"},
                            {"name": "Volatility 24h %", "id": "volatility_24h"},
                        ],
                        data=_prepare_table(top_df),
                        sort_action="native",
                        filter_action="native",
                        page_size=20,
                        style_table={"overflowX": "auto"},
                        style_header={"backgroundColor": "#2d3250", "color": "white",
                                      "fontWeight": "bold", "border": "1px solid #444"},
                        style_cell={"backgroundColor": "#1e2130", "color": "#ddd",
                                    "border": "1px solid #333", "fontSize": "12px"},
                        style_data_conditional=[
                            {"if": {"filter_query": "{pct_change_24h} > 0", "column_id": "pct_change_24h"},
                             "color": "#00d4aa"},
                            {"if": {"filter_query": "{pct_change_24h} < 0", "column_id": "pct_change_24h"},
                             "color": "#ff6b6b"},
                            {"if": {"filter_query": "{pct_change_7d} > 0", "column_id": "pct_change_7d"},
                             "color": "#00d4aa"},
                            {"if": {"filter_query": "{pct_change_7d} < 0", "column_id": "pct_change_7d"},
                             "color": "#ff6b6b"},
                        ],
                    )
                ])
            ], style={"background": "#1e2130", "border": "none"}),
        ]),
    ], className="mb-4"),
])


DARK = {"paper_bgcolor": "#1e2130", "plot_bgcolor": "#1e2130",
        "font": {"color": "#ccc"}, "margin": {"l": 40, "r": 20, "t": 30, "b": 40}}


@app.callback(Output("pie-chart", "figure"), Input("coin-selector", "value"))
def update_pie(_):
    top15 = top_df.head(15).copy()
    fig = px.pie(top15, values="market_cap", names="name",
                 color_discrete_sequence=px.colors.sequential.Tealgrn,
                 hole=0.4)
    fig.update_traces(textposition="inside", textinfo="percent+label", textfont_size=10)
    fig.update_layout(**DARK)
    return fig


@app.callback(Output("bar-chart", "figure"), Input("coin-selector", "value"))
def update_bar(_):
    top10 = top_df.head(10).copy()
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(name="Market Cap", x=top10["symbol"].str.upper(),
                         y=top10["market_cap"], marker_color="#00d4aa", opacity=0.85))
    fig.add_trace(go.Bar(name="24h Volume", x=top10["symbol"].str.upper(),
                         y=top10["total_volume"], marker_color="#7b61ff", opacity=0.85))
    fig.update_layout(barmode="group", **DARK, legend={"orientation": "h", "y": 1.1})
    return fig


@app.callback(Output("history-chart", "figure"), Input("coin-selector", "value"))
def update_history(coin_id):
    if hist_df.empty:
        return go.Figure().update_layout(**DARK)
    df = hist_df[hist_df["coin_id"] == coin_id].copy()
    if df.empty:
        return go.Figure().update_layout(**DARK)
    df["date"] = pd.to_datetime(df["date"])
    df.sort_values("date", inplace=True)

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.7, 0.3],
                        vertical_spacing=0.05)
    fig.add_trace(go.Scatter(x=df["date"], y=df["price"], name="Price",
                             line=dict(color="#00d4aa", width=2),
                             fill="tozeroy", fillcolor="rgba(0,212,170,0.08)"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df["date"], y=df["rolling_avg_7d"], name="7D MA",
                             line=dict(color="#ffd700", width=1.5, dash="dot")), row=1, col=1)
    fig.add_trace(go.Bar(x=df["date"], y=df["volume"], name="Volume",
                         marker_color="#7b61ff", opacity=0.6), row=2, col=1)
    fig.update_layout(**DARK, showlegend=True, legend={"orientation": "h", "y": 1.05})
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    return fig


@app.callback(Output("heatmap", "figure"), Input("coin-selector", "value"))
def update_heatmap(_):
    top20 = top_df.head(20).copy()
    pct_cols = ["pct_change_1h", "pct_change_24h", "pct_change_7d"]
    z = top20[pct_cols].values.T
    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=top20["symbol"].str.upper(),
        y=["1h", "24h", "7d"],
        colorscale=[[0, "#ff4444"], [0.5, "#333"], [1, "#00d4aa"]],
        zmid=0,
        text=np.round(z, 2),
        texttemplate="%{text}%",
        textfont={"size": 9},
        colorbar=dict(tickfont=dict(color="#ccc")),
    ))
    fig.update_layout(**DARK)
    return fig


@app.callback(Output("grouped-bar", "figure"), Input("coin-selector", "value"))
def update_grouped_bar(_):
    top20 = top_df.head(20).copy()
    fig = go.Figure()
    for col, color, label in [
        ("pct_change_1h", "#ffd700", "1h %"),
        ("pct_change_24h", "#00d4aa", "24h %"),
        ("pct_change_7d", "#7b61ff", "7d %"),
    ]:
        fig.add_trace(go.Bar(name=label, x=top20["symbol"].str.upper(),
                             y=top20[col], marker_color=color, opacity=0.8))
    fig.update_layout(barmode="group", **DARK, legend={"orientation": "h", "y": 1.1})
    fig.add_hline(y=0, line_color="#aaa", line_width=0.8)
    return fig


@app.callback(Output("scatter", "figure"), Input("coin-selector", "value"))
def update_scatter(_):
    df = top_df.copy().dropna(subset=["volatility_24h", "volume_to_market_cap", "market_cap"])
    fig = px.scatter(
        df.head(50),
        x="volume_to_market_cap",
        y="volatility_24h",
        size="market_cap",
        color="pct_change_24h",
        hover_name="name",
        color_continuous_scale="RdYlGn",
        size_max=40,
        labels={"volume_to_market_cap": "Volume / Market Cap", "volatility_24h": "Volatility 24h %"},
    )
    fig.update_layout(**DARK, coloraxis_colorbar=dict(tickfont=dict(color="#ccc")))
    return fig


if __name__ == "__main__":
    logger.info("Starting Crypto Dashboard at http://localhost:8050")
    app.run(debug=True, host="0.0.0.0", port=8050)
