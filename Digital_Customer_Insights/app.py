"""
Digital Customer Insights - base project
-----------------------------------------
A simple dashboard that turns raw transaction data into customer insights:
  * KPIs (revenue, customers, orders, average order value)
  * Sales trend, channel and category performance
  * RFM segmentation (Recency, Frequency, Monetary)
  * Churn-risk flagging for inactive customers

Install:  pip install streamlit pandas numpy
Run:      streamlit run digital_customer_insights.py

CSV format (optional upload) - columns:
  customer_id, order_date, amount, channel, category
If no file is uploaded, sample data is generated automatically.
"""

import numpy as np
import pandas as pd
import streamlit as st

REQUIRED_COLUMNS = ["customer_id", "order_date", "amount", "channel", "category"]


# ----------------------------------------------------------------------------
# Data loading
# ----------------------------------------------------------------------------
@st.cache_data
def generate_sample_data(n_customers: int = 500, n_orders: int = 4000, seed: int = 42) -> pd.DataFrame:
    """Create realistic-looking synthetic transaction data."""
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.today().normalize()
    start = end - pd.Timedelta(days=365)

    # Some customers buy more often than others
    weights = rng.pareto(2.0, n_customers) + 1
    weights /= weights.sum()

    df = pd.DataFrame(
        {
            "customer_id": rng.choice([f"C{i:04d}" for i in range(n_customers)], n_orders, p=weights),
            "order_date": start + pd.to_timedelta(rng.integers(0, 366, n_orders), unit="D"),
            "amount": np.round(rng.gamma(2.5, 30, n_orders) + 5, 2),
            "channel": rng.choice(["Website", "Mobile App", "Social Media", "Email"], n_orders, p=[0.4, 0.3, 0.2, 0.1]),
            "category": rng.choice(["Electronics", "Fashion", "Home", "Beauty", "Sports"], n_orders),
        }
    )
    return df


def load_data(uploaded_file) -> pd.DataFrame:
    if uploaded_file is None:
        return generate_sample_data()

    df = pd.read_csv(uploaded_file)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        st.error(f"Uploaded file is missing columns: {', '.join(missing)}")
        st.stop()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date", "customer_id", "amount"])
    return df


# ----------------------------------------------------------------------------
# Analytics
# ----------------------------------------------------------------------------
def compute_rfm(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row per customer with R/F/M values, scores and a segment."""
    snapshot = df["order_date"].max() + pd.Timedelta(days=1)

    rfm = df.groupby("customer_id").agg(
        recency=("order_date", lambda s: (snapshot - s.max()).days),
        frequency=("order_date", "count"),
        monetary=("amount", "sum"),
    )

    # Score 1-5 (5 = best). rank() avoids duplicate-edge errors in qcut.
    rfm["R"] = pd.qcut(rfm["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    rfm["F"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["M"] = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["segment"] = rfm.apply(assign_segment, axis=1)
    return rfm.reset_index()


def assign_segment(row) -> str:
    r, f, m = row["R"], row["F"], row["M"]
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3:
        return "Loyal Customers"
    if r >= 4 and f <= 2:
        return "New / Promising"
    if r <= 2 and f >= 3:
        return "At Risk"
    if r <= 2 and f <= 2:
        return "Lost / Hibernating"
    return "Needs Attention"


# ----------------------------------------------------------------------------
# Dashboard
# ----------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="Digital Customer Insights", page_icon="📊", layout="wide")
    st.title("📊 Digital Customer Insights")
    st.caption("Understand who your customers are, how they buy, and who may leave.")

    # Sidebar
    st.sidebar.header("Data & Filters")
    uploaded = st.sidebar.file_uploader("Upload transactions CSV", type="csv")
    df = load_data(uploaded)

    min_d, max_d = df["order_date"].min().date(), df["order_date"].max().date()
    date_range = st.sidebar.date_input("Date range", (min_d, max_d), min_value=min_d, max_value=max_d)
    channels = st.sidebar.multiselect("Channel", sorted(df["channel"].unique()), default=sorted(df["channel"].unique()))
    categories = st.sidebar.multiselect("Category", sorted(df["category"].unique()), default=sorted(df["category"].unique()))
    churn_days = st.sidebar.slider("Churn-risk: days inactive", 30, 180, 90, step=15)

    if len(date_range) == 2:
        df = df[(df["order_date"].dt.date >= date_range[0]) & (df["order_date"].dt.date <= date_range[1])]
    df = df[df["channel"].isin(channels) & df["category"].isin(categories)]

    if df.empty:
        st.warning("No data for the selected filters.")
        st.stop()

    # KPIs
    revenue = df["amount"].sum()
    orders = len(df)
    customers = df["customer_id"].nunique()
    repeat_rate = (df.groupby("customer_id").size() > 1).mean() * 100

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Revenue", f"{revenue:,.0f}")
    c2.metric("Orders", f"{orders:,}")
    c3.metric("Customers", f"{customers:,}")
    c4.metric("Avg Order Value", f"{revenue / orders:,.2f}")
    c5.metric("Repeat Customers", f"{repeat_rate:.1f}%")

    tab1, tab2, tab3, tab4 = st.tabs(["Sales Trends", "Segments (RFM)", "Churn Risk", "Raw Data"])

    # --- Sales trends
    with tab1:
        monthly = df.set_index("order_date").resample("MS")["amount"].sum().rename("Revenue")
        st.subheader("Monthly revenue")
        st.line_chart(monthly)

        left, right = st.columns(2)
        with left:
            st.subheader("Revenue by channel")
            st.bar_chart(df.groupby("channel")["amount"].sum())
        with right:
            st.subheader("Revenue by category")
            st.bar_chart(df.groupby("category")["amount"].sum())

    # --- RFM
    rfm = compute_rfm(df)
    with tab2:
        st.subheader("Customer segments")
        seg = (
            rfm.groupby("segment")
            .agg(customers=("customer_id", "count"), avg_spend=("monetary", "mean"), avg_orders=("frequency", "mean"))
            .round(2)
            .sort_values("customers", ascending=False)
        )
        left, right = st.columns([1, 1])
        left.bar_chart(seg["customers"])
        right.dataframe(seg, use_container_width=True)

        st.subheader("Top 10 customers by spend")
        st.dataframe(rfm.sort_values("monetary", ascending=False).head(10), use_container_width=True)

    # --- Churn risk
    with tab3:
        at_risk = rfm[(rfm["recency"] > churn_days)].sort_values("monetary", ascending=False)
        st.subheader(f"Customers inactive for more than {churn_days} days")
        st.metric("At-risk customers", f"{len(at_risk):,}", f"{len(at_risk) / len(rfm) * 100:.1f}% of base")
        st.metric("Revenue at risk (lifetime spend)", f"{at_risk['monetary'].sum():,.0f}")
        st.dataframe(at_risk[["customer_id", "recency", "frequency", "monetary", "segment"]], use_container_width=True)
        st.download_button("Download at-risk list (CSV)", at_risk.to_csv(index=False), "at_risk_customers.csv", "text/csv")

        st.info("Suggested action: send a win-back offer to high-spend at-risk customers first.")

    # --- Raw data
    with tab4:
        st.dataframe(df.sort_values("order_date", ascending=False), use_container_width=True)


if __name__ == "__main__":
    main()
