# 台股歷史行情與投資風險分析平台

## 本機執行
1. 安裝 Python 3.10 或更新版本。
2. 在此資料夾開啟終端機。
3. 安裝套件：`pip install -r requirements.txt`
4. 啟動程式：`streamlit run app.py`

## 功能
- 台股歷史行情查詢（上市 .TW、上櫃 .TWO）
- 每日與累積報酬率分析
- 5 日與 20 日移動平均線
- 年化波動率、最大回撤（MDD）
- 歷史 VaR 與 CVaR
- 互動圖表及 CSV 下載

## 注意事項
資料透過 Yahoo Finance / yfinance 取得，可能受外部服務可用性影響。
本程式僅供教學與歷史資料分析，不構成投資建議。
