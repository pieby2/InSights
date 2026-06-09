import re
import json
import traceback
from sqlalchemy import select, delete
from sklearn.cluster import KMeans
import numpy as np

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate

from app.config import settings
from app.graphs.state import InsightsState
from app.services.youtube import get_comment_threads, get_video_stats
from app.db.base import async_session
from app.db.models import AnalysisRun, TopicCluster, VideoInsight, Video, AlertRule, Notification
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Model initialization
# ---------------------------------------------------------------------------
llm = ChatGoogleGenerativeAI(
    model='gemini-2.0-flash',
    google_api_key=settings.gemini_api_key,
    temperature=0,
) if settings.gemini_api_key else None

llm_strong = ChatGoogleGenerativeAI(
    model='gemini-2.5-flash',
    google_api_key=settings.gemini_api_key,
    temperature=0.3,
) if settings.gemini_api_key else None

embeddings = GoogleGenerativeAIEmbeddings(
    model='models/gemini-embedding-001',
    google_api_key=settings.gemini_api_key,
) if settings.gemini_api_key else None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _parse_json(text: str) -> dict:
    """Robustly extract JSON from LLM output that may contain markdown fences."""
    text = text.strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Strip markdown code fences
    text = re.sub(r'^```(?:json)?\s*', '', text)
    text = re.sub(r'\s*```$', '', text)
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass
    # Regex: find the outermost { ... }
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return {}


def _safe_float(val, default=5.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Pipeline nodes
# ---------------------------------------------------------------------------
async def fetch_comments(state: InsightsState) -> dict:
    try:
        threads = await get_comment_threads(state["video_id"], max_results=200)
        if not threads:
            return {"raw_threads": [], "errors": state.get("errors", []) + ["No comments found for this video."]}
        return {"raw_threads": threads}
    except Exception as e:
        print(f"[InSights] fetch_comments error: {e}")
        return {"errors": state.get("errors", []) + [f"Failed to fetch comments: {e}"]}


async def clean_and_filter(state: InsightsState) -> dict:
    try:
        clean = []
        meta = []
        seen = set()
        for t in state.get("raw_threads", []):
            text = t.get("text", "").strip()
            if len(text) > 5 and text.lower() not in seen:
                seen.add(text.lower())
                clean.append(text)
                meta.append({"author": t.get("author"), "likes": t.get("like_count"), "text": text})
        if not clean:
            return {"clean_comments": [], "comment_metadata": [], "errors": state.get("errors", []) + ["No usable comments after filtering."]}
        return {"clean_comments": clean, "comment_metadata": meta}
    except Exception as e:
        print(f"[InSights] clean_and_filter error: {e}")
        return {"errors": state.get("errors", []) + [f"Cleaning failed: {e}"]}


async def extract_topics(state: InsightsState) -> dict:
    try:
        texts = state.get("clean_comments", [])
        if not texts:
            return {"topic_clusters": []}

        # Too few comments – just make one bucket
        if len(texts) < 5 or not embeddings:
            return {"topic_clusters": [{
                "label": "General Discussion",
                "comments": texts,
                "comment_count": len(texts),
                "avg_sentiment": 5.0,
            }]}

        # Embed
        vecs = await embeddings.aembed_documents(texts)
        k = min(max(2, len(texts) // 20), 8)
        kmeans = KMeans(n_clusters=k, random_state=42, n_init="auto").fit(np.array(vecs))

        clusters = []
        for i in range(k):
            idx = np.where(kmeans.labels_ == i)[0]
            cluster_texts = [texts[x] for x in idx]
            label = f"Topic {i + 1}"
            if llm:
                try:
                    resp = await llm.ainvoke(
                        f"Provide a short 2-4 word label summarising these comments. "
                        f"Return ONLY the label, nothing else:\n{' | '.join(cluster_texts[:10])}"
                    )
                    label = resp.content.strip().strip('"').strip("'")[:60]
                except Exception:
                    pass  # keep default label
            clusters.append({
                "label": label,
                "comments": cluster_texts,
                "comment_count": len(idx),
                "avg_sentiment": 5.0,
            })
        return {"topic_clusters": clusters}
    except Exception as e:
        print(f"[InSights] extract_topics error: {e}")
        traceback.print_exc()
        # Fallback: single cluster so the pipeline can still continue
        texts = state.get("clean_comments", [])
        return {"topic_clusters": [{
            "label": "General Discussion",
            "comments": texts,
            "comment_count": len(texts),
            "avg_sentiment": 5.0,
        }]}


async def score_sentiment(state: InsightsState) -> dict:
    try:
        clusters = state.get("topic_clusters", [])
        if not llm or not clusters:
            return {"topic_sentiment": {}, "overall_sentiment": 5.0}

        ts = {}
        total_weighted = 0.0
        total_count = 0
        prompt = ChatPromptTemplate.from_messages([
            ("system", "Rate the overall sentiment of the following comments on a scale of 1.0 (very negative) to 10.0 (very positive). Return ONLY a JSON object with a single key 'score'."),
            ("user", "{comments}"),
        ])
        chain = prompt | llm

        for c in clusters:
            try:
                resp = await chain.ainvoke({"comments": " | ".join(c["comments"][:15])})
                parsed = _parse_json(resp.content)
                score = _safe_float(parsed.get("score"), 5.0)
                score = max(1.0, min(10.0, score))
            except Exception:
                score = 5.0
            ts[c["label"]] = score
            c["avg_sentiment"] = score
            total_weighted += score * c["comment_count"]
            total_count += c["comment_count"]

        overall = total_weighted / max(1, total_count)
        return {"topic_clusters": clusters, "topic_sentiment": ts, "overall_sentiment": round(overall, 1)}
    except Exception as e:
        print(f"[InSights] score_sentiment error: {e}")
        return {"topic_sentiment": {}, "overall_sentiment": 5.0}


async def separate_creator_topic(state: InsightsState) -> dict:
    try:
        if not llm:
            return {"creator_sentiment": {"score": 5.0}}
        prompt = ChatPromptTemplate.from_messages([
            ("system", "Evaluate how the commenters feel about the video creator/channel. Return ONLY a JSON object with a single key 'score' (1.0 to 10.0)."),
            ("user", "{comments}"),
        ])
        comments_text = " | ".join(state.get("clean_comments", [])[:30])
        resp = await (prompt | llm).ainvoke({"comments": comments_text})
        parsed = _parse_json(resp.content)
        score = _safe_float(parsed.get("score"), 5.0)
        return {"creator_sentiment": {"score": max(1.0, min(10.0, score))}}
    except Exception as e:
        print(f"[InSights] separate_creator_topic error: {e}")
        return {"creator_sentiment": {"score": 5.0}}


async def generate_summary(state: InsightsState) -> dict:
    try:
        if not llm_strong:
            return {"summary": "N/A", "top_praises": [], "top_complaints": [], "top_requests": [], "top_questions": []}

        # Build a rich context string from all cluster comments
        cluster_info = []
        for c in state.get("topic_clusters", []):
            sample = " | ".join(c.get("comments", [])[:15])
            cluster_info.append(
                f"Topic: {c['label']} (Sentiment: {c.get('avg_sentiment', 5.0):.1f}, {c.get('comment_count', 0)} comments)\n"
                f"Sample comments: {sample}"
            )
        data = (
            f"Video: {state.get('video_title', 'Unknown')}\n"
            f"Overall Sentiment: {state.get('overall_sentiment', 5.0):.1f}/10\n"
            f"Total comments analyzed: {len(state.get('clean_comments', []))}\n\n"
            + "\n\n".join(cluster_info)
        )

        prompt = ChatPromptTemplate.from_messages([
            ("system",
             "You are analysing YouTube video comments. Based on the data below, produce a JSON object with these keys:\n"
             "- \"summary\": A 2-3 sentence executive summary of the audience sentiment.\n"
             "- \"top_praises\": A list of 3-5 specific things viewers praised.\n"
             "- \"top_complaints\": A list of 3-5 specific things viewers complained about.\n"
             "- \"top_requests\": A list of 3-5 specific things viewers requested or wished for.\n"
             "- \"top_questions\": A list of 3-5 questions viewers asked.\n"
             "Return ONLY valid JSON, no markdown fences, no explanation."),
            ("user", "{data}"),
        ])

        resp = await (prompt | llm_strong).ainvoke({"data": data})
        res = _parse_json(resp.content)

        return {
            "summary": res.get("summary", "Analysis completed but summary could not be generated."),
            "top_praises": res.get("top_praises", []),
            "top_complaints": res.get("top_complaints", []),
            "top_requests": res.get("top_requests", []),
            "top_questions": res.get("top_questions", []),
        }
    except Exception as e:
        print(f"[InSights] generate_summary error: {e}")
        traceback.print_exc()
        return {
            "summary": "Analysis completed but summary generation encountered an error.",
            "top_praises": [],
            "top_complaints": [],
            "top_requests": [],
            "top_questions": [],
        }


async def evaluate_alerts(state: InsightsState) -> dict:
    try:
        decisions = []
        async with async_session() as session:
            result = await session.execute(
                select(AlertRule).where(AlertRule.user_id == state["user_id"])
            )
            rules = result.scalars().all()
            for r in rules:
                if r.rule_type == "sentiment_drop" and state.get("overall_sentiment", 5.0) < r.threshold:
                    decisions.append({
                        "rule_id": r.id,
                        "signal_type": "criticism",
                        "importance": r.importance_level,
                        "message": f"Sentiment dropped to {state.get('overall_sentiment', 5.0):.1f}",
                    })
        return {"alert_decisions": decisions}
    except Exception as e:
        print(f"[InSights] evaluate_alerts error: {e}")
        return {"alert_decisions": []}


async def store_results(state: InsightsState) -> dict:
    """Persist analysis results to the database. This node always runs."""
    try:
        # Fetch video stats from YouTube
        try:
            stats = await get_video_stats(state["video_id"])
        except Exception:
            stats = {"view_count": 0, "comment_count": 0}

        has_errors = bool(state.get("errors"))

        async with async_session() as session:
            # Clean up any previous insights for this video to avoid duplicates
            old_insights = await session.execute(
                select(VideoInsight).where(VideoInsight.video_id == state["video_db_id"])
            )
            for oi in old_insights.scalars().all():
                # Delete topic clusters for the old run
                await session.execute(
                    delete(TopicCluster).where(TopicCluster.analysis_run_id == oi.analysis_run_id)
                )
                old_run = await session.get(AnalysisRun, oi.analysis_run_id)
                if old_run:
                    await session.delete(old_run)
                await session.delete(oi)
            await session.flush()

            # Create new analysis run
            run = AnalysisRun(
                video_id=state["video_db_id"],
                status="completed" if not has_errors else "failed",
                error_message="\n".join(state.get("errors", [])) if has_errors else None,
            )
            session.add(run)
            await session.flush()

            # Only store insights if we have actual data
            if not has_errors and state.get("topic_clusters"):
                for tc in state.get("topic_clusters", []):
                    session.add(TopicCluster(
                        analysis_run_id=run.id,
                        label=tc["label"],
                        comment_count=tc["comment_count"],
                        avg_sentiment=tc["avg_sentiment"],
                        representative_comments=tc["comments"][:10],
                    ))

                insight = VideoInsight(
                    video_id=state["video_db_id"],
                    analysis_run_id=run.id,
                    overall_sentiment=state.get("overall_sentiment", 5.0),
                    creator_sentiment=state.get("creator_sentiment", {}).get("score", 5.0),
                    topic_sentiment=state.get("topic_sentiment", {}),
                    summary_text=state.get("summary", ""),
                    top_praises=state.get("top_praises", []),
                    top_complaints=state.get("top_complaints", []),
                    top_requests=state.get("top_requests", []),
                    top_questions=state.get("top_questions", []),
                    comment_texts=state.get("clean_comments", [])[:500],
                    analyzed_at=datetime.now(timezone.utc),
                )
                session.add(insight)

            # Update video status
            video = await session.get(Video, state["video_db_id"])
            if video:
                video.status = "failed" if has_errors else "done"
                video.comment_count = len(state.get("clean_comments", []))
                video.view_count = stats.get("view_count", 0)

            # Create alert notifications
            for alert in state.get("alert_decisions", []):
                session.add(Notification(
                    user_id=state["user_id"],
                    video_id=state["video_db_id"],
                    alert_rule_id=alert["rule_id"],
                    signal_type=alert["signal_type"],
                    importance=alert["importance"],
                    title="Alert",
                    message=alert["message"],
                ))

            await session.commit()

        print(f"[InSights] Analysis {'FAILED' if has_errors else 'COMPLETED'} for video {state['video_id']}")
        if has_errors:
            print(f"[InSights] Errors: {state.get('errors')}")
        return {}

    except Exception as e:
        print(f"[InSights] store_results CRITICAL error: {e}")
        traceback.print_exc()
        # Last resort: try to mark the video as failed
        try:
            async with async_session() as session:
                video = await session.get(Video, state["video_db_id"])
                if video:
                    video.status = "failed"
                    await session.commit()
        except Exception:
            pass
        return {"errors": state.get("errors", []) + [str(e)]}
