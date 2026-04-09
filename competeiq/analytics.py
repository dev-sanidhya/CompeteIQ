from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from competeiq.config import PROCESSED_DIR


POSITIVE_WORDS = {
    "good", "great", "excellent", "sturdy", "durable", "smooth", "value",
    "nice", "awesome", "premium", "strong", "lightweight", "spacious",
    "beautiful", "reliable", "worth", "best", "satisfied", "happy",
}
NEGATIVE_WORDS = {
    "bad", "poor", "worst", "weak", "flimsy", "broken", "damage", "damaged",
    "issue", "problem", "expensive", "average", "poorly", "defect", "cheap",
    "scratch", "scratches", "poor", "disappointed", "late", "hard", "small",
}
ASPECT_KEYWORDS = {
    "Wheels": ["wheel", "spinner", "rolling", "roll"],
    "Handle": ["handle", "pull rod", "trolley"],
    "Material": ["material", "body", "shell", "polycarbonate", "polypropylene", "plastic"],
    "Zipper": ["zip", "zipper", "chain"],
    "Size": ["size", "space", "spacious", "capacity"],
    "Durability": ["durable", "durability", "sturdy", "strong", "broken", "damage", "scratch"],
    "Lock": ["lock", "tsa"],
    "Value": ["price", "value", "money", "expensive", "budget"],
}
STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "very", "good", "nice", "bag",
    "product", "quality", "travel", "luggage", "trolley", "suitcase", "from",
    "are", "was", "but", "have", "has", "its", "too", "not", "you", "all",
    "why", "did", "pick", "others", "more", "than", "about", "they", "them",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z']+", text.lower())


def _sentiment_score(text: str) -> float:
    tokens = _tokenize(text)
    if not tokens:
        return 0.0
    positive_hits = sum(token in POSITIVE_WORDS for token in tokens)
    negative_hits = sum(token in NEGATIVE_WORDS for token in tokens)
    return round((positive_hits - negative_hits) / max(len(tokens) ** 0.5, 1.0), 4)


def _extract_themes(texts: pd.Series, *, positive: bool, top_n: int = 5) -> str:
    counter: Counter[str] = Counter()
    for text in texts.fillna(""):
        tokens = [token for token in _tokenize(text) if token not in STOPWORDS and len(token) > 3]
        counter.update(tokens)
    themes = [word for word, _ in counter.most_common(top_n)]
    return ", ".join(themes)


def _aspect_score(text: str, aspect: str) -> float:
    tokens = set(_tokenize(text))
    keywords = ASPECT_KEYWORDS[aspect]
    if not any(keyword.replace(" ", "") in "".join(tokens) or keyword in tokens for keyword in keywords):
        return 0.0
    return _sentiment_score(text)


def _bucket_price(price: float) -> str:
    if pd.isna(price):
        return "Unknown"
    if price < 2500:
        return "Value"
    if price < 4500:
        return "Mid"
    return "Premium"


def _normalize_score(series: pd.Series) -> pd.Series:
    if series.nunique(dropna=True) <= 1:
        return pd.Series(0.5, index=series.index)
    return (series - series.min()) / (series.max() - series.min())


def build_analytics(
    products_df: pd.DataFrame,
    reviews_df: pd.DataFrame,
    aspect_mentions_df: pd.DataFrame,
) -> dict[str, pd.DataFrame | dict[str, object]]:
    reviews = reviews_df.copy()
    reviews["review_text"] = reviews["review_text"].fillna("")
    reviews["review_title"] = reviews["review_title"].fillna("")
    reviews["combined_text"] = (reviews["review_title"] + " " + reviews["review_text"]).str.strip()
    reviews["sentiment_score"] = reviews["combined_text"].apply(_sentiment_score)
    reviews["sentiment_label"] = np.where(
        reviews["sentiment_score"] > 0.12,
        "Positive",
        np.where(reviews["sentiment_score"] < -0.12, "Negative", "Neutral"),
    )

    products = products_df.copy()
    products["price_band"] = products["current_price"].apply(_bucket_price)
    products["discount_percent"] = products["discount_percent"].fillna(0)
    products["rating"] = products["rating"].fillna(0)
    products["review_count"] = products["review_count"].fillna(0)
    products["current_price"] = products["current_price"].fillna(products["list_price"])
    products["value_score"] = (
        0.45 * (products["rating"] / 5.0)
        + 0.3 * (1 - _normalize_score(products["current_price"].fillna(products["current_price"].median())))
        + 0.25 * _normalize_score(products["discount_percent"])
    ).round(3)

    if not reviews.empty:
        review_brand_summary = (
            reviews.groupby("brand")
            .agg(
                sentiment_score=("sentiment_score", "mean"),
                reviews_analyzed=("asin", "count"),
                positive_share=("sentiment_label", lambda s: (s == "Positive").mean()),
                negative_share=("sentiment_label", lambda s: (s == "Negative").mean()),
            )
            .reset_index()
        )
    else:
        review_brand_summary = pd.DataFrame(
            columns=["brand", "sentiment_score", "reviews_analyzed", "positive_share", "negative_share"]
        )

    brand_summary = (
        products.groupby("brand")
        .agg(
            avg_price=("current_price", "mean"),
            avg_list_price=("list_price", "mean"),
            avg_discount=("discount_percent", "mean"),
            avg_rating=("rating", "mean"),
            total_review_count=("review_count", "sum"),
            products_tracked=("asin", "count"),
            premium_mix=("price_band", lambda s: (s == "Premium").mean()),
            value_score=("value_score", "mean"),
        )
        .reset_index()
        .merge(review_brand_summary, on="brand", how="left")
    )

    pros_cons = []
    for brand, brand_reviews in reviews.groupby("brand"):
        pros_cons.append(
            {
                "brand": brand,
                "top_praise_themes": _extract_themes(
                    brand_reviews.loc[brand_reviews["sentiment_label"] == "Positive", "combined_text"],
                    positive=True,
                ),
                "top_complaint_themes": _extract_themes(
                    brand_reviews.loc[brand_reviews["sentiment_label"] == "Negative", "combined_text"],
                    positive=False,
                ),
                "review_trust_signal": round(
                    brand_reviews["combined_text"]
                    .str.lower()
                    .str.replace(r"\s+", " ", regex=True)
                    .duplicated()
                    .mean(),
                    3,
                ),
            }
        )
    brand_summary = brand_summary.merge(pd.DataFrame(pros_cons), on="brand", how="left")

    product_sentiment = (
        reviews.groupby("asin")
        .agg(
            visible_reviews=("asin", "count"),
            sentiment_score=("sentiment_score", "mean"),
            praise_themes=("combined_text", lambda s: _extract_themes(s, positive=True, top_n=4)),
        )
        .reset_index()
    )
    negative_reviews = reviews.loc[reviews["sentiment_label"] == "Negative"].copy()
    product_negative = (
        negative_reviews.groupby("asin")
        .agg(
            complaint_themes=("combined_text", lambda s: _extract_themes(s, positive=False, top_n=4)),
        )
        .reset_index()
    )
    product_summary = (
        products.merge(product_sentiment, on="asin", how="left")
        .merge(product_negative, on="asin", how="left")
    )

    aspect_rows: list[dict[str, object]] = []
    for aspect in ASPECT_KEYWORDS:
        aspect_scores = (
            reviews.assign(aspect_score=reviews["combined_text"].apply(lambda text: _aspect_score(text, aspect)))
            .groupby(["brand", "asin"])["aspect_score"]
            .mean()
            .reset_index()
        )
        aspect_scores["aspect"] = aspect
        aspect_rows.extend(aspect_scores.to_dict("records"))

    aspect_sentiment = pd.DataFrame(aspect_rows)
    if not aspect_mentions_df.empty:
        aspect_sentiment = aspect_sentiment.merge(
            aspect_mentions_df.groupby(["brand", "asin", "aspect"], as_index=False)
            .agg(
                mention_count=("mentions", "sum"),
                positive_mentions=("positive_mentions", "sum"),
                negative_mentions=("negative_mentions", "sum"),
            ),
            on=["brand", "asin", "aspect"],
            how="left",
        )
    else:
        aspect_sentiment["mention_count"] = 0
        aspect_sentiment["positive_mentions"] = 0
        aspect_sentiment["negative_mentions"] = 0

    agent_insights = _build_agent_insights(brand_summary, product_summary, aspect_sentiment)
    metadata = {
        "brands_tracked": int(products["brand"].nunique()),
        "products_tracked": int(len(products)),
        "reviews_tracked": int(len(reviews)),
        "avg_sentiment": round(float(reviews["sentiment_score"].mean()), 4) if not reviews.empty else 0.0,
        "price_range": {
            "min": float(products["current_price"].min()) if not products.empty else 0.0,
            "max": float(products["current_price"].max()) if not products.empty else 0.0,
        },
    }

    return {
        "products": products,
        "reviews": reviews,
        "brand_summary": brand_summary,
        "product_summary": product_summary,
        "aspect_sentiment": aspect_sentiment,
        "agent_insights": pd.DataFrame(agent_insights),
        "metadata": metadata,
    }


def _build_agent_insights(
    brand_summary: pd.DataFrame,
    product_summary: pd.DataFrame,
    aspect_sentiment: pd.DataFrame,
) -> list[dict[str, object]]:
    insights: list[dict[str, object]] = []
    if brand_summary.empty:
        return insights

    best_value = brand_summary.sort_values("value_score", ascending=False).iloc[0]
    insights.append(
        {
            "insight_type": "Value Leader",
            "headline": f"{best_value['brand']} leads on value-for-money.",
            "detail": (
                f"It combines an average price of Rs. {best_value['avg_price']:.0f} with "
                f"{best_value['avg_rating']:.2f} average rating and a value score of {best_value['value_score']:.2f}."
            ),
        }
    )

    premium = brand_summary.sort_values("avg_price", ascending=False).iloc[0]
    insights.append(
        {
            "insight_type": "Premium Positioning",
            "headline": f"{premium['brand']} is the clearest premium-priced brand.",
            "detail": (
                f"It has the highest average selling price at Rs. {premium['avg_price']:.0f} "
                f"and a premium-mix score of {premium['premium_mix']:.0%}."
            ),
        }
    )

    discount = brand_summary.sort_values("avg_discount", ascending=False).iloc[0]
    insights.append(
        {
            "insight_type": "Discount Dependence",
            "headline": f"{discount['brand']} appears most reliant on discounting.",
            "detail": (
                f"Its average discount is {discount['avg_discount']:.1f}%, higher than the peer set, "
                f"which suggests sharper promotions are driving conversion."
            ),
        }
    )

    if not aspect_sentiment.empty:
        durability = (
            aspect_sentiment.loc[aspect_sentiment["aspect"] == "Durability"]
            .groupby("brand", as_index=False)
            .agg(
                durability_score=("aspect_score", "mean"),
                negative_mentions=("negative_mentions", "sum"),
            )
            .sort_values(["negative_mentions", "durability_score"], ascending=[False, True])
        )
        if not durability.empty:
            row = durability.iloc[0]
            insights.append(
                {
                    "insight_type": "Durability Risk",
                    "headline": f"{row['brand']} shows the strongest durability warning signal.",
                    "detail": (
                        f"It has the highest durability-related negative mention load ({int(row['negative_mentions'])}) "
                        f"among tracked brands."
                    ),
                }
            )

    anomaly = product_summary.sort_values(["rating", "sentiment_score"], ascending=[False, True]).head(1)
    if not anomaly.empty:
        row = anomaly.iloc[0]
        insights.append(
            {
                "insight_type": "Rating-Sentiment Mismatch",
                "headline": f"{row['brand']} has a product where ratings stay high despite softer review language.",
                "detail": (
                    f"{row['product_title'][:110]} has a {row['rating']:.1f} rating but a visible-review sentiment score "
                    f"of {row['sentiment_score']:.2f}, which is worth checking for hidden pain points."
                ),
            }
        )

    return insights[:5]


def write_analytics(outputs: dict[str, pd.DataFrame | dict[str, object]]) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for key in ["products", "reviews", "brand_summary", "product_summary", "aspect_sentiment", "agent_insights"]:
        assert isinstance(outputs[key], pd.DataFrame)
        outputs[key].to_csv(PROCESSED_DIR / f"{key}.csv", index=False)

    metadata = outputs["metadata"]
    assert isinstance(metadata, dict)
    (PROCESSED_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
