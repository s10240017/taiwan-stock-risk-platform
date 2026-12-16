import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import date, timedelta

st.set_page_config(
    page_title="台股歷史行情與投資風險分析平台",
    page_icon="📈",
    layout="wide"
)

st.title("📈 台股歷史行情與投資風險分析平台")
st.caption("Taiwan Stock Analytics & Risk Assessment Platform")
st.markdown(
    "查詢台灣上市櫃股票歷史行情，並透過統計方法分析報酬率、技術指標與歷史風險。"
)

@st.cache_data(ttl=900, show_spinner=False)
def load_stock_data(ticker: str, start_date: date, end_date: date):
    """取得股票歷史資料；yfinance 的 end 日期不包含當日，因此加一天。"""
    stock = yf.Ticker(ticker)
    data = stock.history(
        start=start_date.isoformat(),
        end=(end_date + timedelta(days=1)).isoformat(),
        auto_adjust=False
    )

    if data is None or data.empty:
        return pd.DataFrame()

    # 某些資料版本可能回傳 MultiIndex 欄位，統一整理成單層欄位。
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)

    data = data.copy()
    data.index = pd.to_datetime(data.index)
    if data.index.tz is not None:
        data.index = data.index.tz_localize(None)

    price_col = "Adj Close" if "Adj Close" in data.columns else "Close"
    data["分析價格"] = pd.to_numeric(data[price_col], errors="coerce")
    data["每日報酬率"] = data["分析價格"].pct_change()
    data["累積報酬率"] = (1 + data["每日報酬率"].fillna(0)).cumprod() - 1
    data["MA5"] = data["分析價格"].rolling(5).mean()
    data["MA20"] = data["分析價格"].rolling(20).mean()
    return data.dropna(subset=["分析價格"])


def calculate_risk(data: pd.DataFrame, confidence: float):
    returns = data["每日報酬率"].dropna()
    if len(returns) < 2:
        return None

    daily_volatility = returns.std()
    annualized_volatility = daily_volatility * np.sqrt(252)

    wealth_index = pd.concat([
    pd.Series([1.0], index=[returns.index[0] - pd.Timedelta(days=1)]),
    (1 + returns).cumprod()
    ])

    running_peak = wealth_index.cummax()
    drawdown = wealth_index / running_peak - 1
    max_drawdown = drawdown.min()

    quantile_return = returns.quantile(1 - confidence)
    historical_var = -quantile_return
    tail_returns = returns[returns <= quantile_return]
    historical_cvar = -tail_returns.mean() if not tail_returns.empty else np.nan

    return {
        "平均每日報酬率": returns.mean(),
        "每日報酬率標準差": daily_volatility,
        "年化波動率": annualized_volatility,
        "最大回撤": max_drawdown,
        "歷史 VaR": historical_var,
        "歷史 CVaR": historical_cvar,
        "報酬率筆數": len(returns),
        "報酬率": returns,
        "回撤序列": drawdown
    }


with st.sidebar:
    st.header("🔎 查詢設定")
    ticker = st.text_input(
        "台股代號",
        value="2330.TW",
        help="上市股票通常使用 .TW；上櫃股票通常使用 .TWO，例如 6488.TWO。"
    ).strip().upper()

    today = date.today()
    default_start = today - timedelta(days=365)
    start_date = st.date_input("開始日期", value=default_start)
    end_date = st.date_input("結束日期", value=today)

    confidence_label = st.selectbox("風險信賴水準", ["95%", "99%"], index=0)
    confidence = 0.95 if confidence_label == "95%" else 0.99

    fetch_button = st.button("取得資料並分析", type="primary", use_container_width=True)

st.info(
    "使用方式：輸入台股代號（例如 2330.TW），選擇日期區間及風險信賴水準，"
    "再按「取得資料並分析」。"
)

if "stock_data" not in st.session_state:
    st.session_state.stock_data = pd.DataFrame()
    st.session_state.current_ticker = ""

if fetch_button:
    if not ticker:
        st.error("請輸入股票代號。")
    elif start_date >= end_date:
        st.error("開始日期必須早於結束日期。")
    else:
        try:
            with st.spinner("正在取得 Yahoo Finance 歷史資料，請稍候..."):
                result = load_stock_data(ticker, start_date, end_date)
            if result.empty:
                st.error("查無資料。請確認股票代號、上市櫃後綴（.TW / .TWO）及日期區間。")
                st.session_state.stock_data = pd.DataFrame()
            else:
                st.session_state.stock_data = result
                st.session_state.current_ticker = ticker
                st.success(f"成功取得 {ticker} 的 {len(result):,} 筆交易日資料。")
        except Exception as exc:
            st.error("資料取得失敗，可能是網路連線或 Yahoo Finance 暫時無法回應。")
            st.caption(f"錯誤資訊：{exc}")

data = st.session_state.stock_data
current_ticker = st.session_state.current_ticker

if not data.empty:
    risk = calculate_risk(data, confidence)
    if risk is None:
        st.warning("目前資料筆數不足，無法進行完整風險分析。")
    else:
        latest_price = data["分析價格"].iloc[-1]
        first_price = data["分析價格"].iloc[0]
        total_return = latest_price / first_price - 1

        st.subheader(f"📊 {current_ticker} 分析總覽")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("最新分析價格", f"{latest_price:,.2f}")
        c2.metric("區間累積報酬率", f"{total_return:.2%}")
        c3.metric("年化波動率", f"{risk['年化波動率']:.2%}")
        c4.metric("最大回撤（MDD）", f"{risk['最大回撤']:.2%}")

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "股票歷史行情", "報酬率分析", "技術指標", "投資風險評估", "資料與下載"
        ])

        with tab1:
            st.subheader("歷史價格走勢")
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=data.index, y=data["分析價格"],
                mode="lines", name="分析價格"
            ))
            fig.update_layout(
                xaxis_title="日期", yaxis_title="價格",
                hovermode="x unified", height=480
            )
            st.plotly_chart(fig, use_container_width=True)

            if "Volume" in data.columns:
                volume_fig = go.Figure()
                volume_fig.add_trace(go.Bar(
                    x=data.index, y=data["Volume"], name="成交量"
                ))
                volume_fig.update_layout(
                    title="每日成交量", xaxis_title="日期",
                    yaxis_title="成交量", height=300
                )
                st.plotly_chart(volume_fig, use_container_width=True)

        with tab2:
            st.subheader("每日與累積報酬率")
            returns_fig = make_subplots(
                rows=2, cols=1, shared_xaxes=True,
                subplot_titles=("每日報酬率", "累積報酬率"),
                vertical_spacing=0.12
            )
            returns_fig.add_trace(
                go.Bar(x=data.index, y=data["每日報酬率"], name="每日報酬率"),
                row=1, col=1
            )
            returns_fig.add_trace(
                go.Scatter(
                    x=data.index, y=data["累積報酬率"],
                    mode="lines", name="累積報酬率"
                ),
                row=2, col=1
            )
            returns_fig.update_layout(height=620, hovermode="x unified")
            returns_fig.update_yaxes(tickformat=".1%")
            st.plotly_chart(returns_fig, use_container_width=True)

            st.write(f"平均每日報酬率：**{risk['平均每日報酬率']:.4%}**")

        with tab3:
            st.subheader("移動平均線分析")
            ma_fig = go.Figure()
            ma_fig.add_trace(go.Scatter(
                x=data.index, y=data["分析價格"],
                mode="lines", name="分析價格"
            ))
            ma_fig.add_trace(go.Scatter(
                x=data.index, y=data["MA5"],
                mode="lines", name="5 日移動平均線"
            ))
            ma_fig.add_trace(go.Scatter(
                x=data.index, y=data["MA20"],
                mode="lines", name="20 日移動平均線"
            ))
            ma_fig.update_layout(
                xaxis_title="日期", yaxis_title="價格",
                hovermode="x unified", height=500
            )
            st.plotly_chart(ma_fig, use_container_width=True)
            st.caption("移動平均線為歷史價格的平滑指標，不代表未來價格走勢。")

        with tab4:
            st.subheader(f"歷史風險評估（{confidence_label} 信賴水準）")
            r1, r2, r3 = st.columns(3)
            r1.metric("每日報酬率標準差", f"{risk['每日報酬率標準差']:.2%}")
            r2.metric("歷史 VaR", f"{risk['歷史 VaR']:.2%}")
            r3.metric("歷史 CVaR", f"{risk['歷史 CVaR']:.2%}")

            risk_fig = go.Figure()
            risk_fig.add_trace(go.Histogram(
                x=risk["報酬率"], nbinsx=40, name="每日報酬率分布"
            ))
            risk_fig.add_vline(
                x=-risk["歷史 VaR"], line_dash="dash",
                annotation_text="VaR 門檻"
            )
            risk_fig.update_layout(
                title="每日報酬率分布與 VaR 門檻",
                xaxis_title="每日報酬率", yaxis_title="交易日數",
                height=420
            )
            st.plotly_chart(risk_fig, use_container_width=True)

            drawdown_fig = go.Figure()
            drawdown_fig.add_trace(go.Scatter(
                x=risk["回撤序列"].index,
                y=risk["回撤序列"],
                mode="lines", fill="tozeroy", name="回撤"
            ))
            drawdown_fig.update_layout(
                title="歷史回撤走勢",
                xaxis_title="日期", yaxis_title="回撤幅度",
                yaxis_tickformat=".1%", height=380
            )
            st.plotly_chart(drawdown_fig, use_container_width=True)
            st.caption(
                "VaR 與 CVaR 採歷史模擬法，以所選期間的每日報酬率估計。"
                "結果受樣本期間與市場狀況影響，不代表未來損失上限。"
            )

        with tab5:
            st.subheader("歷史資料")
            display_cols = [
                col for col in [
                    "Open", "High", "Low", "Close", "Adj Close",
                    "Volume", "分析價格", "每日報酬率", "累積報酬率", "MA5", "MA20"
                ] if col in data.columns
            ]
            st.dataframe(data[display_cols], use_container_width=True)

            csv_data = data.to_csv(index=True).encode("utf-8-sig")
            st.download_button(
                "⬇️ 下載完整分析資料（CSV）",
                data=csv_data,
                file_name=f"{current_ticker.replace('.', '_')}_stock_analysis.csv",
                mime="text/csv",
                use_container_width=True
            )

            summary = pd.DataFrame({
                "分析項目": [
                    "股票代號", "資料筆數", "平均每日報酬率",
                    "每日報酬率標準差", "年化波動率", "最大回撤",
                    f"{confidence_label} 歷史 VaR", f"{confidence_label} 歷史 CVaR"
                ],
                "分析結果": [
                    current_ticker, risk["報酬率筆數"],
                    risk["平均每日報酬率"], risk["每日報酬率標準差"],
                    risk["年化波動率"], risk["最大回撤"],
                    risk["歷史 VaR"], risk["歷史 CVaR"]
                ]
            })
            st.download_button(
                "⬇️ 下載風險分析摘要（CSV）",
                data=summary.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"{current_ticker.replace('.', '_')}_risk_summary.csv",
                mime="text/csv",
                use_container_width=True
            )

else:
    st.markdown("### 👋 歡迎使用")
    st.write(
        "請從左側輸入台股代號與日期區間，再按下「取得資料並分析」，"
        "系統就會開始整理歷史行情並計算相關統計指標。"
    )
    st.write("**可先測試的股票代號：** `2330.TW`、`2317.TW`、`2454.TW`、`0050.TW`、`6488.TWO`")

st.divider()
st.caption(
    "資料來源：Yahoo Finance（透過 yfinance 套件取得）。"
    "本平台僅供教學、研究及歷史資料分析，不構成任何投資建議。"
)
