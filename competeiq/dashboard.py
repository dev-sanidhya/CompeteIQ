from __future__ import annotations

import math

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from competeiq.data_loader import dataset_exists, load_dataset


PALETTE = {
    "bg": "#f4efe6",
    "card": "#fbf7f0",
    "ink": "#18140f",
    "muted": "#6c6257",
    "accent": "#ba5b37",
    "accent_soft": "#e8b28c",
    "accent_dark": "#8a3d20",
    "line": "#dbcbb8",
}


def _inject_styles() -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{
            background:
                radial-gradient(circle at top left, rgba(232,178,140,0.35), transparent 26%),
                linear-gradient(180deg, {PALETTE["bg"]} 0%, #f7f2ea 55%, #efe7db 100%);
            color: {PALETTE["ink"]};
        }}
        .block-container {{
            padding-top: 2rem;
            padding-bottom: 3rem;
        }}
        .metric-card {{
            background: {PALETTE["card"]};
            border: 1px solid {PALETTE["line"]};
            border-radius: 20px;
            padding: 1rem 1.1rem;
            box-shadow: 0 14px 40px rgba(52, 33, 17, 0.06);
            min-height: 126px;
        }}
        .metric-label {{
            color: {PALETTE["muted"]};
            font-size: 0.84rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
        }}
        .metric-value {{
            color: {PALETTE["ink"]};
            font-size: 2rem;
            line-height: 1.1;
            font-weight: 700;
            margin-top: 0.4rem;
        }}
        .metric-note {{
            color: {PALETTE["muted"]};
            font-size: 0.9rem;
            margin-top: 0.45rem;
        }}
        .insight-card {{
            background: linear-gradient(135deg, rgba(186,91,55,0.12), rgba(251,247,240,0.9));
            border: 1px solid {PALETTE["line"]};
            border-radius: 18px;
            padding: 1rem 1.1rem;
            height: 100%;
        }}
        .insight-kicker {{
            color: {PALETTE["accent_dark"]};
            font-size: 0.8rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 0.4rem;
        }}
        .section-shell {{
            background: rgba(251,247,240,0.76);
            border: 1px solid {PALETTE["line"]};
            border-radius: 24px;
            padding: 1rem 1.2rem 1.2rem 1.2rem;
            box-shadow: 0 20px 50px rgba(52, 33, 17, 0.05);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _format_inr(value: float | int | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "NA"
    return f"Rs. {value:,.0f}"


def _score_label(score: float) -> str:
    if score >= 0.35:
        return "Strongly positive"
    if score >= 0.15:
        return "Positive"
    if score <= -0.15:
        return "Negative"
    return "Mixed"


def _metric_card(label: str, value: str, note: str) -> str:
    return (
        f"<div class='metric-card'>"
        f"<div class='metric-label'>{label}</div>"
        f"<div class='metric-value'>{value}</div>"
        f"<div class='metric-note'>{note}</div>"
        f"</div>"
    )


def _filtered_frames(dataset: dict[str, pd.DataFrame], brands: list[str], price_range: tuple[float, float], min_rating: float, sizes: list[str], sentiments: list[str]) -> dict[str, pd.DataFrame]:
    products = dataset["product_summary"].copy()
    reviews = dataset["reviews"].copy()
    aspects = dataset["aspect_sentiment"].copy()
    brands_filter = brands or sorted(products["brand"].dropna().unique().tolist())
    sentiment_filter = sentiments or ["Positive", "Neutral", "Negative"]

    products = products.loc[
        products["brand"].isin(brands_filter)
        & products["current_price"].between(price_range[0], price_range[1])
        & (products["rating"] >= min_rating)
        & products["size_category"].isin(sizes)
    ].copy()

    reviews = reviews.loc[
        reviews["brand"].isin(brands_filter)
        & reviews["asin"].isin(products["asin"])
        & reviews["sentiment_label"].isin(sentiment_filter)
    ].copy()

    aspects = aspects.loc[aspects["asin"].isin(products["asin"])].copy()
    brand_summary = dataset["brand_summary"].loc[dataset["brand_summary"]["brand"].isin(brands_filter)].copy()
    brand_summary = brand_summary.loc[brand_summary["brand"].isin(products["brand"].unique())].copy()
    agent_insights = dataset["agent_insights"].loc[
        dataset["agent_insights"]["headline"].str.contains("|".join(brands_filter), case=False, na=False)
    ].copy()
    if agent_insights.empty:
        agent_insights = dataset["agent_insights"].copy()

    return {
        "products": products,
        "reviews": reviews,
        "aspects": aspects,
        "brand_summary": brand_summary,
        "agent_insights": agent_insights,
    }


def _overview_tab(frames: dict[str, pd.DataFrame], metadata: dict[str, object]) -> None:
    products = frames["products"]
    reviews = frames["reviews"]
    brand_summary = frames["brand_summary"]

    total_brands = int(products["brand"].nunique())
    total_products = int(len(products))
    total_reviews = int(len(reviews))
    avg_sentiment = float(reviews["sentiment_score"].mean()) if not reviews.empty else 0.0

    cols = st.columns(4)
    cards = [
        ("Brands tracked", str(total_brands), "Peer set inside the current filter."),
        ("Products analyzed", str(total_products), "Live product sample from Amazon India."),
        ("Visible reviews", str(total_reviews), "Review snippets harvested from product pages."),
        ("Avg sentiment", f"{avg_sentiment:.2f}", _score_label(avg_sentiment)),
    ]
    for col, card in zip(cols, cards):
        col.markdown(_metric_card(*card), unsafe_allow_html=True)

    left, right = st.columns([1.15, 0.85])
    with left:
        st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
        scatter = brand_summary.copy()
        scatter["sentiment_label"] = scatter["sentiment_score"].apply(_score_label)
        fig = px.scatter(
            scatter,
            x="avg_price",
            y="sentiment_score",
            size="total_review_count",
            color="avg_discount",
            hover_name="brand",
            color_continuous_scale=["#e8b28c", "#ba5b37", "#6d2f1a"],
            labels={
                "avg_price": "Average selling price",
                "sentiment_score": "Visible-review sentiment",
                "avg_discount": "Average discount %",
            },
        )
        fig.update_layout(
            title="Who wins on sentiment relative to price?",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color=PALETTE["ink"],
            margin=dict(l=10, r=10, t=50, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
        price_mix = (
            products.groupby(["brand", "price_band"]).size().reset_index(name="products")
        )
        fig = px.bar(
            price_mix,
            x="brand",
            y="products",
            color="price_band",
            barmode="stack",
            color_discrete_map={"Premium": "#8a3d20", "Mid": "#ba5b37", "Value": "#e8b28c", "Unknown": "#bdb2a2"},
            title="Premium versus mass-market positioning",
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color=PALETTE["ink"],
            margin=dict(l=10, r=10, t=50, b=10),
            legend_title_text="Price band",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
    st.subheader("Agent Insights")
    insight_cols = st.columns(min(5, max(1, len(frames["agent_insights"]))))
    for col, (_, row) in zip(insight_cols, frames["agent_insights"].head(5).iterrows()):
        col.markdown(
            (
                "<div class='insight-card'>"
                f"<div class='insight-kicker'>{row['insight_type']}</div>"
                f"<div><strong>{row['headline']}</strong></div>"
                f"<div style='margin-top:0.55rem;color:{PALETTE['muted']}'>{row['detail']}</div>"
                "</div>"
            ),
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def _comparison_tab(frames: dict[str, pd.DataFrame]) -> None:
    brand_summary = frames["brand_summary"].copy()
    if brand_summary.empty:
        st.info("No brands match the active filter set.")
        return

    st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
    fig = px.bar(
        brand_summary.sort_values("sentiment_score", ascending=False),
        x="brand",
        y=["avg_price", "avg_discount"],
        barmode="group",
        title="Brand pricing and discount posture",
        labels={"value": "Metric", "variable": "Metric"},
        color_discrete_sequence=[PALETTE["accent_dark"], PALETTE["accent_soft"]],
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=PALETTE["ink"],
        margin=dict(l=10, r=10, t=50, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    table = brand_summary[
        [
            "brand",
            "avg_price",
            "avg_discount",
            "avg_rating",
            "reviews_analyzed",
            "sentiment_score",
            "value_score",
            "top_praise_themes",
            "top_complaint_themes",
            "review_trust_signal",
        ]
    ].copy()
    table = table.rename(
        columns={
            "brand": "Brand",
            "avg_price": "Avg price",
            "avg_discount": "Avg discount %",
            "avg_rating": "Avg rating",
            "reviews_analyzed": "Visible reviews",
            "sentiment_score": "Sentiment",
            "value_score": "Value score",
            "top_praise_themes": "Top praise",
            "top_complaint_themes": "Top complaints",
            "review_trust_signal": "Repetition risk",
        }
    )
    st.dataframe(
        table.style.format(
            {
                "Avg price": lambda v: _format_inr(v),
                "Avg discount %": "{:.1f}",
                "Avg rating": "{:.2f}",
                "Sentiment": "{:.2f}",
                "Value score": "{:.2f}",
                "Repetition risk": "{:.2%}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )


def _aspect_tab(frames: dict[str, pd.DataFrame]) -> None:
    aspects = frames["aspects"].copy()
    if aspects.empty:
        st.info("Aspect sentiment is unavailable for the current slice.")
        return

    heatmap = (
        aspects.groupby(["brand", "aspect"], as_index=False)
        .agg(
            aspect_score=("aspect_score", "mean"),
            negative_mentions=("negative_mentions", "sum"),
            mention_count=("mention_count", "sum"),
        )
    )
    fig = px.density_heatmap(
        heatmap,
        x="aspect",
        y="brand",
        z="aspect_score",
        color_continuous_scale=["#7e2f2f", "#edd8c2", "#497b58"],
        title="Aspect-level sentiment by brand",
        text_auto=".2f",
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=PALETTE["ink"],
        margin=dict(l=10, r=10, t=50, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)

    risk_table = heatmap.sort_values(["negative_mentions", "aspect_score"], ascending=[False, True])
    st.dataframe(
        risk_table.rename(
            columns={
                "brand": "Brand",
                "aspect": "Aspect",
                "aspect_score": "Aspect sentiment",
                "negative_mentions": "Negative mentions",
                "mention_count": "Mentions",
            }
        ).style.format({"Aspect sentiment": "{:.2f}"}),
        use_container_width=True,
        hide_index=True,
    )


def _product_drilldown_tab(frames: dict[str, pd.DataFrame], dataset: dict[str, pd.DataFrame]) -> None:
    products = frames["products"].copy().sort_values(["value_score", "rating"], ascending=[False, False])
    reviews = frames["reviews"].copy()
    if products.empty:
        st.info("No products match the current filters.")
        return

    options = products.apply(
        lambda row: f"{row['brand']} | {row['product_title'][:92]} | {_format_inr(row['current_price'])}",
        axis=1,
    ).tolist()
    selected_label = st.selectbox("Select a product", options)
    selected = products.iloc[options.index(selected_label)]

    hero_left, hero_right = st.columns([1.15, 0.85])
    with hero_left:
        st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
        st.subheader(selected["product_title"])
        st.markdown(
            f"[Open Amazon listing]({selected['product_url']})  |  {selected['brand']}  |  {selected['size_category']}  |  {_format_inr(selected['current_price'])}"
        )
        st.write(
            f"Discount: {selected['discount_percent']:.1f}% | Rating: {selected['rating']:.1f} | "
            f"Visible review sentiment: {selected['sentiment_score']:.2f} ({_score_label(selected['sentiment_score'])})"
        )
        st.write(
            f"Praise themes: {selected['praise_themes'] or 'NA'}"
        )
        st.write(
            f"Complaint themes: {selected['complaint_themes'] or 'NA'}"
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with hero_right:
        st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
        product_aspects = dataset["aspect_sentiment"].loc[dataset["aspect_sentiment"]["asin"] == selected["asin"]].copy()
        if not product_aspects.empty:
            fig = px.bar(
                product_aspects.sort_values("aspect_score", ascending=False),
                x="aspect",
                y="aspect_score",
                color="negative_mentions",
                color_continuous_scale=["#edd8c2", "#ba5b37", "#7e2f2f"],
                title="Aspect scores for the selected product",
            )
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font_color=PALETTE["ink"],
                margin=dict(l=10, r=10, t=50, b=10),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No aspect rows for this product.")
        st.markdown("</div>", unsafe_allow_html=True)

    selected_reviews = reviews.loc[reviews["asin"] == selected["asin"]].copy()
    if not selected_reviews.empty:
        st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
        st.subheader("Visible review snippets")
        review_table = selected_reviews[
            ["review_rating", "review_date", "review_title", "review_text", "sentiment_label", "sentiment_score"]
        ].rename(
            columns={
                "review_rating": "Stars",
                "review_date": "Date",
                "review_title": "Title",
                "review_text": "Snippet",
                "sentiment_label": "Sentiment",
                "sentiment_score": "Score",
            }
        )
        st.dataframe(
            review_table.style.format({"Score": "{:.2f}", "Stars": "{:.1f}"}),
            use_container_width=True,
            hide_index=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)


def _sidebar_downloads(frames: dict[str, pd.DataFrame]) -> None:
    st.sidebar.divider()
    st.sidebar.subheader("Exports")
    st.sidebar.download_button(
        label="Download filtered products CSV",
        data=frames["products"].to_csv(index=False).encode("utf-8"),
        file_name="competeiq_filtered_products.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.sidebar.download_button(
        label="Download filtered reviews CSV",
        data=frames["reviews"].to_csv(index=False).encode("utf-8"),
        file_name="competeiq_filtered_reviews.csv",
        mime="text/csv",
        use_container_width=True,
    )


def run_dashboard() -> None:
    st.set_page_config(
        page_title="CompeteIQ",
        page_icon="🧳",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_styles()

    st.title("CompeteIQ")
    st.caption("Competitive intelligence dashboard for Amazon India luggage brands")

    if not dataset_exists():
        st.warning(
            "Dataset not found yet. Run `python scripts/build_dataset.py` to generate the cleaned dataset."
        )
        st.stop()
    dataset = load_dataset()
    products = dataset["product_summary"]
    reviews = dataset["reviews"]
    metadata = dataset["metadata"]

    st.sidebar.header("Filters")
    all_brands = sorted(products["brand"].dropna().unique().tolist())
    selected_brands = st.sidebar.multiselect("Brands", all_brands, default=all_brands)
    price_min = float(products["current_price"].min())
    price_max = float(products["current_price"].max())
    selected_price = st.sidebar.slider(
        "Selling price range",
        min_value=int(price_min),
        max_value=int(price_max),
        value=(int(price_min), int(price_max)),
        step=100,
    )
    min_rating = st.sidebar.slider("Minimum rating", min_value=0.0, max_value=5.0, value=3.5, step=0.1)
    all_sizes = sorted(products["size_category"].dropna().unique().tolist())
    selected_sizes = st.sidebar.multiselect("Luggage size", all_sizes, default=all_sizes)
    sentiment_options = ["Positive", "Neutral", "Negative"]
    selected_sentiments = st.sidebar.multiselect("Review sentiment", sentiment_options, default=sentiment_options)

    frames = _filtered_frames(
        dataset,
        selected_brands,
        selected_price,
        min_rating,
        selected_sizes,
        selected_sentiments,
    )
    _sidebar_downloads(frames)

    with st.expander("Methodology snapshot"):
        st.write(
            "CompeteIQ samples Amazon India search results brand-by-brand, enriches products from product pages, "
            "extracts visible review snippets and aspect mention blocks, then computes lexical sentiment, theme summaries, "
            "value-for-money scores, and agent-style competitive insights."
        )

    tabs = st.tabs(["Overview", "Brand Comparison", "Aspect Lens", "Product Drilldown"])
    with tabs[0]:
        _overview_tab(frames, metadata)
    with tabs[1]:
        _comparison_tab(frames)
    with tabs[2]:
        _aspect_tab(frames)
    with tabs[3]:
        _product_drilldown_tab(frames, dataset)
