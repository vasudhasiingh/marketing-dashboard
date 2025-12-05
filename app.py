import streamlit as st
import pandas as pd
import numpy as np
import altair as alt

# ---------------------------
# Helper functions
# ---------------------------

@st.cache_data
def load_data(path: str = "marketing_data.csv") -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df


def compute_derived_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Avoid division by zero using np.where
    df["roas"] = np.where(df["spend"] > 0, df["revenue"] / df["spend"], 0)
    df["cac"] = np.where(df["new_customers"] > 0, df["spend"] / df["new_customers"], 0)
    df["ctr"] = np.where(df["impressions"] > 0, df["clicks"] / df["impressions"], 0)
    df["cvr"] = np.where(df["clicks"] > 0, df["purchases"] / df["clicks"], 0)
    df["gross_profit"] = df["revenue"] - df["cogs"]
    df["marketing_pct_revenue"] = np.where(
        df["revenue"] > 0, df["spend"] / df["revenue"], 0
    )

    # Simple toy LTV estimate (for demo purposes only)
    avg_order_value = np.where(
        df["purchases"] > 0, df["revenue"] / df["purchases"], 0
    )
    df["ltv_per_customer"] = avg_order_value * 3  # assume 3x repeat factor
    df["blended_cac_vs_ltv"] = np.where(
        df["cac"] > 0, df["ltv_per_customer"] / df["cac"], 0
    )

    # Toy payback period in months: (CAC / (Revenue per customer per month))
    revenue_per_customer = np.where(
        (df["new_customers"] + df["returning_customers"]) > 0,
        df["revenue"] / (df["new_customers"] + df["returning_customers"]),
        0,
    )
    monthly_revenue_per_customer = revenue_per_customer  # simplified
    df["payback_months"] = np.where(
        monthly_revenue_per_customer > 0,
        df["cac"] / monthly_revenue_per_customer,
        np.nan,
    )

    return df


def kpi_row(metrics: dict):
    """
    Render KPIs as a row of metric cards.
    metrics: {"label": value}
    """
    cols = st.columns(len(metrics))
    for col, (label, value) in zip(cols, metrics.items()):
        if isinstance(value, float):
            # Heuristic formatting
            if "Rate" in label or "ROAS" in label:
                fmt_value = f"{value:0.2f}"
            elif "%" in label:
                fmt_value = f"{value*100:0.1f}%"
            else:
                fmt_value = f"{value:,.2f}"
        else:
            fmt_value = f"{value:,.0f}"
        col.metric(label, fmt_value)


# ---------------------------
# Main App
# ---------------------------

def main():
    st.set_page_config(
        page_title="Marketing Performance Dashboard",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("📊 Marketing Performance Dashboard")

    st.caption(
        "Designed for both **CMO** (growth & marketing performance) and **CFO** "
        "(financial efficiency & profitability)."
    )

    # Load & prep data
    df_raw = load_data()
    df = compute_derived_metrics(df_raw)

    # -----------------------
    # Global Filters (Sidebar)
    # -----------------------
    st.sidebar.header("Global Filters")

    min_date = df["date"].min()
    max_date = df["date"].max()

    date_range = st.sidebar.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    if isinstance(date_range, tuple):
        start_date, end_date = date_range
    else:
        # If user only picks a single date
        start_date = date_range
        end_date = date_range

    channels = df["channel"].unique().tolist()
    selected_channels = st.sidebar.multiselect(
        "Channels", options=channels, default=channels
    )

    # Filter data
    mask = (
        (df["date"] >= pd.to_datetime(start_date))
        & (df["date"] <= pd.to_datetime(end_date))
        & (df["channel"].isin(selected_channels))
    )
    df_filtered = df[mask]

    if df_filtered.empty:
        st.warning("No data for the selected filters. Please adjust your filters.")
        return

    # Tabs for CMO vs CFO
    tab_cmo, tab_cfo = st.tabs(["CMO View – Growth & Performance", "CFO View – Financial Impact"])

    # -----------------------
    # CMO View
    # -----------------------
    with tab_cmo:
        st.subheader("CMO Overview – Growth & Marketing Efficiency")

        agg = df_filtered.agg(
            {
                "revenue": "sum",
                "spend": "sum",
                "new_customers": "sum",
                "returning_customers": "sum",
                "impressions": "sum",
                "clicks": "sum",
                "purchases": "sum",
            }
        )

        total_revenue = agg["revenue"]
        total_spend = agg["spend"]
        total_new_customers = agg["new_customers"]
        total_customers = agg["new_customers"] + agg["returning_customers"]
        total_impressions = agg["impressions"]
        total_clicks = agg["clicks"]
        total_purchases = agg["purchases"]

        roas = total_revenue / total_spend if total_spend > 0 else 0
        cac = total_spend / total_new_customers if total_new_customers > 0 else 0
        ctr = total_clicks / total_impressions if total_impressions > 0 else 0
        cvr = total_purchases / total_clicks if total_clicks > 0 else 0

        kpi_row(
            {
                "Total Revenue": total_revenue,
                "ROAS": roas,
                "CAC": cac,
                "New Customers": total_new_customers,
                "Conversion Rate (CVR)": cvr,
            }
        )

        st.markdown("---")
        st.markdown("### Channel Performance Overview")

        channel_agg = (
            df_filtered.groupby("channel")
            .agg(
                {
                    "spend": "sum",
                    "revenue": "sum",
                    "new_customers": "sum",
                    "impressions": "sum",
                    "clicks": "sum",
                    "purchases": "sum",
                }
            )
            .reset_index()
        )
        channel_agg["roas"] = np.where(
            channel_agg["spend"] > 0,
            channel_agg["revenue"] / channel_agg["spend"],
            0,
        )
        channel_agg["cac"] = np.where(
            channel_agg["new_customers"] > 0,
            channel_agg["spend"] / channel_agg["new_customers"],
            0,
        )

        # Spend vs Revenue by channel (simplified – two charts side by side)
        col_spend, col_rev = st.columns(2)

        with col_spend:
            st.markdown("**Spend by Channel**")
            spend_chart = (
                alt.Chart(channel_agg)
                .mark_bar()
                .encode(
                    x=alt.X("channel:N", title="Channel"),
                    y=alt.Y("spend:Q", title="Spend"),
                    tooltip=["channel", "spend"],
                )
                .properties(height=300)
            )
            st.altair_chart(spend_chart, use_container_width=True)

        with col_rev:
            st.markdown("**Revenue by Channel**")
            revenue_chart = (
                alt.Chart(channel_agg)
                .mark_bar()
                .encode(
                    x=alt.X("channel:N", title="Channel"),
                    y=alt.Y("revenue:Q", title="Revenue"),
                    tooltip=["channel", "revenue"],
                )
                .properties(height=300)
            )
            st.altair_chart(revenue_chart, use_container_width=True)

        # ROAS by channel
        roas_chart = (
            alt.Chart(channel_agg)
            .mark_bar()
            .encode(
                x=alt.X("channel:N", title="Channel"),
                y=alt.Y("roas:Q", title="ROAS"),
                tooltip=["channel", "roas"],
            )
            .properties(height=300)
        )
        st.altair_chart(roas_chart, use_container_width=True)

        st.markdown("### Performance Over Time")

        daily_agg = (
            df_filtered.groupby("date")
            .agg({"spend": "sum", "revenue": "sum", "new_customers": "sum"})
            .reset_index()
        )
        daily_agg["roas"] = np.where(
            daily_agg["spend"] > 0, daily_agg["revenue"] / daily_agg["spend"], 0
        )
        daily_agg["cac"] = np.where(
            daily_agg["new_customers"] > 0,
            daily_agg["spend"] / daily_agg["new_customers"],
            0,
        )

        col1, col2 = st.columns(2)

        with col1:
            roas_trend = (
                alt.Chart(daily_agg)
                .mark_line(point=True)
                .encode(
                    x=alt.X("date:T", title="Date"),
                    y=alt.Y("roas:Q", title="ROAS"),
                    tooltip=["date", "roas"],
                )
                .properties(height=250)
            )
            st.altair_chart(roas_trend, use_container_width=True)

        with col2:
            cac_trend = (
                alt.Chart(daily_agg)
                .mark_line(point=True)
                .encode(
                    x=alt.X("date:T", title="Date"),
                    y=alt.Y("cac:Q", title="CAC"),
                    tooltip=["date", "cac"],
                )
                .properties(height=250)
            )
            st.altair_chart(cac_trend, use_container_width=True)

        st.markdown("### Top Campaigns by ROAS")

        campaign_agg = (
            df_filtered.groupby(["channel", "campaign"])
            .agg({"spend": "sum", "revenue": "sum", "purchases": "sum"})
            .reset_index()
        )
        campaign_agg["roas"] = np.where(
            campaign_agg["spend"] > 0,
            campaign_agg["revenue"] / campaign_agg["spend"],
            0,
        )

        top_campaigns = campaign_agg.sort_values("roas", ascending=False).head(10)
        st.dataframe(
            top_campaigns[
                ["channel", "campaign", "spend", "revenue", "purchases", "roas"]
            ]
        )

    # -----------------------
    # CFO View
    # -----------------------
    with tab_cfo:
        st.subheader("CFO Overview – Financial Impact & Efficiency")

        agg = df_filtered.agg(
            {
                "revenue": "sum",
                "spend": "sum",
                "gross_profit": "sum",
                "marketing_pct_revenue": "mean",
                "ltv_per_customer": "mean",
                "cac": "mean",
                "payback_months": "mean",
            }
        )

        total_revenue = agg["revenue"]
        total_spend = agg["spend"]
        gross_profit = agg["gross_profit"]
        marketing_pct_rev = agg["marketing_pct_revenue"]
        avg_ltv = agg["ltv_per_customer"]
        avg_cac = agg["cac"]
        avg_payback = agg["payback_months"]

        kpi_row(
            {
                "Total Ad Spend": total_spend,
                "Marketing % of Revenue": marketing_pct_rev,
                "Gross Profit After Marketing": gross_profit - total_spend,
                "Blended LTV": avg_ltv,
                "Blended CAC": avg_cac,
            }
        )

        st.markdown("---")
        st.markdown("### Spend & Budget View")

        daily_agg = (
            df_filtered.groupby("date")
            .agg({"spend": "sum", "revenue": "sum", "gross_profit": "sum"})
            .reset_index()
        )
        daily_agg["marketing_pct_revenue"] = np.where(
            daily_agg["revenue"] > 0,
            daily_agg["spend"] / daily_agg["revenue"],
            0,
        )

        spend_trend = (
            alt.Chart(daily_agg)
            .mark_area()
            .encode(
                x=alt.X("date:T", title="Date"),
                y=alt.Y("spend:Q", title="Total Spend"),
                tooltip=["date", "spend"],
            )
            .properties(height=250)
        )
        st.altair_chart(spend_trend, use_container_width=True)

        st.markdown("### Channel-Level Profitability")

        channel_profit = (
            df_filtered.groupby("channel")
            .agg({"revenue": "sum", "spend": "sum", "gross_profit": "sum"})
            .reset_index()
        )
        channel_profit["contribution_margin"] = (
            channel_profit["gross_profit"] - channel_profit["spend"]
        )

        profit_chart = (
            alt.Chart(channel_profit)
            .mark_bar()
            .encode(
                x=alt.X("channel:N", title="Channel"),
                y=alt.Y("contribution_margin:Q", title="Contribution Margin"),
                tooltip=["channel", "revenue", "spend", "gross_profit", "contribution_margin"],
            )
            .properties(height=300)
        )
        st.altair_chart(profit_chart, use_container_width=True)

        st.markdown("### Simple Forecasting & Scenario Modeling")

        col1, col2, col3 = st.columns(3)
        with col1:
            forecast_spend = st.number_input(
                "Planned Spend Next Period",
                min_value=0.0,
                value=float(total_spend) if total_spend > 0 else 10000.0,
                step=1000.0,
            )
        with col2:
            forecast_roas = st.number_input(
                "Expected ROAS",
                min_value=0.0,
                value=2.5,
                step=0.1,
            )
        with col3:
            forecast_cac = st.number_input(
                "Expected CAC",
                min_value=0.0,
                value=float(avg_cac) if avg_cac > 0 else 50.0,
                step=1.0,
            )

        forecast_revenue = forecast_spend * forecast_roas
        forecast_new_customers = (
            forecast_spend / forecast_cac if forecast_cac > 0 else np.nan
        )

        st.markdown("#### Scenario Output")
        kpi_row(
            {
                "Forecasted Revenue": forecast_revenue,
                "Forecasted New Customers": forecast_new_customers,
            }
        )

        st.caption(
            "Note: This is a simplified model intended to illustrate how finance can "
            "stress test marketing scenarios."
        )


if __name__ == "__main__":
    main()
