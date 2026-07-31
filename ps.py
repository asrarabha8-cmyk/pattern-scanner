"""
Pattern Scanner - Streamlit Dashboard (فحص كامل للسوق الأمريكي)
شرح النمط:
- اليوم: إغلاق > إغلاق أمس، وإغلاق > افتتاح (شمعة خضراء قوية)
- أمس: إغلاق > إغلاق قبل يومين (يوم صاعد)
- قبل يومين: إغلاق > إغلاق قبل 3 أيام (يوم صاعد)
- قبل 3 أيام: إغلاق < إغلاق قبل 4 أيام (يوم هابط)

للتشغيل محلياً:
    pip install streamlit yfinance pandas requests --break-system-packages
    streamlit run pattern_scanner.py

للنشر على الآيفون: ارفعه على GitHub وانشره عبر share.streamlit.io
requirements.txt يجب أن يحتوي: streamlit, yfinance, pandas, requests
"""

import streamlit as st
import pandas as pd
import yfinance as yf
import requests
from io import StringIO
from datetime import datetime

st.set_page_config(page_title="Pattern Scanner", layout="wide")

NASDAQ_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
OTHER_URL = "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"


@st.cache_data(ttl=86400)
def fetch_all_us_tickers():
    """يجلب قائمة كل رموز NASDAQ و NYSE و AMEX من ملفات nasdaqtrader الرسمية"""
    tickers = []
    try:
        r1 = requests.get(NASDAQ_URL, timeout=15)
        df1 = pd.read_csv(StringIO(r1.text), sep="|")
        df1 = df1[df1["Test Issue"] == "N"]
        tickers += df1["Symbol"].dropna().tolist()
    except Exception:
        pass

    try:
        r2 = requests.get(OTHER_URL, timeout=15)
        df2 = pd.read_csv(StringIO(r2.text), sep="|")
        df2 = df2[df2["Test Issue"] == "N"]
        # Exchange: N=NYSE, A=AMEX, P=NYSE Arca
        tickers += df2["ACT Symbol"].dropna().tolist()
    except Exception:
        pass

    # تنظيف: إزالة الرموز اللي فيها رموز خاصة (warrants, units, etc)
    clean = [t for t in tickers if isinstance(t, str) and t.isalpha() and len(t) <= 5]
    return sorted(set(clean))


def check_pattern(df: pd.DataFrame) -> bool:
    if len(df) < 5:
        return False
    c0, c1, c2, c3, c4 = (
        df["Close"].iloc[-1], df["Close"].iloc[-2], df["Close"].iloc[-3],
        df["Close"].iloc[-4], df["Close"].iloc[-5],
    )
    o0 = df["Open"].iloc[-1]
    return (c0 > c1) and (c0 > o0) and (c1 > c2) and (c2 > c3) and (c3 < c4)


def scan_batch(tickers_batch, period):
    """يجلب بيانات مجموعة رموز دفعة واحدة (أسرع بكثير من رمز-رمز)"""
    matches = []
    try:
        data = yf.download(
            tickers_batch, period=period, group_by="ticker",
            threads=True, progress=False, auto_adjust=True,
        )
    except Exception:
        return matches

    for ticker in tickers_batch:
        try:
            if len(tickers_batch) == 1:
                df = data
            else:
                df = data[ticker]
            df = df.dropna()
            if df.empty or not check_pattern(df):
                continue
            last = df.iloc[-1]
            prev_close = df["Close"].iloc[-2]

            # الحجم النسبي = حجم اليوم ÷ متوسط حجم آخر 20 يوم (بدون اليوم الحالي)
            vol_window = df["Volume"].iloc[-21:-1] if len(df) >= 21 else df["Volume"].iloc[:-1]
            avg_volume_20d = float(vol_window.mean()) if len(vol_window) > 0 else float("nan")
            today_volume = float(last["Volume"])
            rel_volume = round(today_volume / avg_volume_20d, 2) if avg_volume_20d > 0 else float("nan")

            matches.append({
                "الرمز": ticker,
                "الإغلاق": round(float(last["Close"]), 2),
                "الافتتاح": round(float(last["Open"]), 2),
                "التغير %": round(float((last["Close"] - prev_close) / prev_close * 100), 2),
                "الحجم": int(last["Volume"]),
                "متوسط حجم 20 يوم": int(avg_volume_20d) if avg_volume_20d == avg_volume_20d else 0,
                "الحجم النسبي": rel_volume,
            })
        except Exception:
            continue
    return matches


def main():
    st.title("📊 Pattern Scanner - فحص كامل للسوق الأمريكي")
    st.caption("هبوط يوم واحد ← صعود يومين ← شمعة تأكيد خضراء قوية")

    with st.sidebar:
        st.header("⚙️ الإعدادات")
        mode = st.radio("طريقة الفحص", ["رموز يدوية", "كل السوق الأمريكي (تلقائي)"])

        if mode == "رموز يدوية":
            tickers_input = st.text_area(
                "الرموز (مفصولة بفاصلة)",
                value="AAPL, MSFT, NVDA, TSLA, AMD, GOOGL, META, AMZN",
                height=100,
            )
            tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]
        else:
            st.info("سيتم جلب كل رموز NASDAQ + NYSE + AMEX تلقائياً (~7000+ رمز)")
            min_price = st.number_input("أقل سعر إغلاق ($)", value=1.0, min_value=0.0)
            min_volume = st.number_input("أقل حجم تداول (آخر يوم)", value=100000, min_value=0, step=50000)
            limit = st.slider("أقصى عدد رموز للفحص (لتسريع الفحص)", 100, 8000, 1500, step=100)
            tickers = None  # سيُجلب لاحقاً

        period = st.selectbox("الفترة الزمنية", ["1mo", "3mo", "6mo"], index=1,
                               help="يفضل 3mo أو أكثر لحساب متوسط الحجم 20 يوم بدقة")
        min_rel_volume = st.number_input(
            "أقل حجم نسبي (اليوم ÷ متوسط 20 يوم)", value=0.0, min_value=0.0, step=0.5,
            help="1.0 = طبيعي، أعلى من 1.5-2 يدل على اهتمام غير معتاد بالسهم",
        )
        batch_size = st.slider("حجم الدفعة الواحدة", 20, 200, 100, step=20,
                                help="عدد الرموز المطلوبة من ياهو فايننس دفعة واحدة")
        run_scan = st.button("🔍 بدء الفحص", type="primary")

    if run_scan:
        if tickers is None:
            with st.spinner("جاري تحميل قائمة كل رموز السوق..."):
                all_tickers = fetch_all_us_tickers()
            if not all_tickers:
                st.error("تعذر جلب قائمة الرموز. تحقق من الاتصال بالإنترنت.")
                return
            st.caption(f"تم جلب {len(all_tickers)} رمز من السوق — سيتم فحص أول {limit}")
            tickers = all_tickers[:limit]

        if not tickers:
            st.warning("لا توجد رموز للفحص")
            return

        results = []
        batches = [tickers[i:i + batch_size] for i in range(0, len(tickers), batch_size)]
        progress = st.progress(0)
        status = st.empty()

        for i, batch in enumerate(batches):
            status.text(f"جاري فحص الدفعة {i + 1}/{len(batches)} ({len(batch)} رمز)...")
            batch_results = scan_batch(batch, period)
            results.extend(batch_results)
            progress.progress((i + 1) / len(batches))

        status.empty()
        progress.empty()

        # فلترة حسب السعر والحجم إذا كان فحص السوق الكامل
        if mode == "كل السوق الأمريكي (تلقائي)" and results:
            results = [r for r in results if r["الإغلاق"] >= min_price and r["الحجم"] >= min_volume]

        # فلترة حسب الحجم النسبي (تنطبق على كلا الوضعين)
        if min_rel_volume > 0 and results:
            results = [r for r in results if r["الحجم النسبي"] == r["الحجم النسبي"] and r["الحجم النسبي"] >= min_rel_volume]

        if results:
            st.success(f"✅ تم العثور على {len(results)} سهم مطابق للنمط")
            result_df = pd.DataFrame(results).sort_values("الحجم النسبي", ascending=False)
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
        st.info("اختر طريقة الفحص من القائمة الجانبية واضغط على 'بدء الفحص'")


if __name__ == "__main__":
    main()
