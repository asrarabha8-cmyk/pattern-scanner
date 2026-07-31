"""
Pattern Scanner - Streamlit Dashboard
شرح النمط:
- اليوم: إغلاق > إغلاق أمس، وإغلاق > افتتاح (شمعة خضراء قوية)
- أمس: إغلاق > إغلاق قبل يومين (يوم صاعد)
- قبل يومين: إغلاق > إغلاق قبل 3 أيام (يوم صاعد)
- قبل 3 أيام: إغلاق < إغلاق قبل 4 أيام (يوم هابط)

للتشغيل:
    pip install streamlit yfinance pandas --break-system-packages
    streamlit run pattern_scanner.py
"""

import streamlit as st
import pandas as pd
import yfinance as yf
from datetime import datetime

st.set_page_config(page_title="Pattern Scanner", layout="wide")


def check_pattern(df: pd.DataFrame) -> bool:
    """يتحقق من تحقق الشروط الخمسة على آخر صف من البيانات"""
    if len(df) < 5:
        return False

    c0 = df["Close"].iloc[-1]
    c1 = df["Close"].iloc[-2]
    c2 = df["Close"].iloc[-3]
    c3 = df["Close"].iloc[-4]
    c4 = df["Close"].iloc[-5]
    o0 = df["Open"].iloc[-1]

    cond1 = c0 > c1
    cond2 = c0 > o0
    cond3 = c1 > c2
    cond4 = c2 > c3
    cond5 = c3 < c4

    return cond1 and cond2 and cond3 and cond4 and cond5


@st.cache_data(ttl=3600)
def fetch_data(ticker: str, period: str = "3mo"):
    try:
        data = yf.download(ticker, period=period, progress=False, auto_adjust=True)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        return data
    except Exception:
        return None


def main():
    st.title("📊 Pattern Scanner - ماسح الأنماط السعرية")
    st.caption("هبوط يوم واحد ← صعود يومين ← شمعة تأكيد خضراء قوية")

    with st.sidebar:
        st.header("⚙️ الإعدادات")
        tickers_input = st.text_area(
            "الرموز (مفصولة بفاصلة)",
            value="AAPL, MSFT, NVDA, TSLA, AMD, GOOGL, META, AMZN",
            height=100,
        )
        period = st.selectbox("الفترة الزمنية", ["1mo", "3mo", "6mo", "1y"], index=1)
        run_scan = st.button("🔍 بدء الفحص", type="primary")

    if run_scan:
        tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]
        results = []
        progress = st.progress(0)
        status = st.empty()

        for i, ticker in enumerate(tickers):
            status.text(f"جاري فحص {ticker} ...")
            df = fetch_data(ticker, period)
            if df is not None and not df.empty and check_pattern(df):
                last = df.iloc[-1]
                results.append(
                    {
                        "الرمز": ticker,
                        "الإغلاق": round(float(last["Close"]), 2),
                        "الافتتاح": round(float(last["Open"]), 2),
                        "التغير %": round(
                            float((last["Close"] - df["Close"].iloc[-2]) / df["Close"].iloc[-2] * 100), 2
                        ),
                        "الحجم": int(last["Volume"]),
                    }
                )
            progress.progress((i + 1) / len(tickers))

        status.empty()
        progress.empty()

        if results:
            st.success(f"✅ تم العثور على {len(results)} سهم مطابق للنمط")
            result_df = pd.DataFrame(results).sort_values("التغير %", ascending=False)
            st.dataframe(result_df, use_container_width=True, hide_index=True)

            st.download_button(
                "⬇️ تحميل النتائج CSV",
                result_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"pattern_scan_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
            )
        else:
            st.warning("لا توجد أسهم مطابقة للنمط حالياً")

        st.caption(f"آخر تحديث: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    else:
        st.info("أدخل الرموز المطلوبة من القائمة الجانبية واضغط على 'بدء الفحص'")


if __name__ == "__main__":
    main()
