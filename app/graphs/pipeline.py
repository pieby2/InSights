from langgraph.graph import StateGraph, END
from app.graphs.state import InsightsState
from app.graphs.nodes import (
    fetch_comments, clean_and_filter, extract_topics,
    score_sentiment, separate_creator_topic, generate_summary,
    evaluate_alerts, store_results
)

def should_continue(state: InsightsState):
    if state.get("errors"):
        return "store_results"
    return "next"

workflow = StateGraph(InsightsState)

workflow.add_node("fetch", fetch_comments)
workflow.add_node("clean", clean_and_filter)
workflow.add_node("topics", extract_topics)
workflow.add_node("sentiment", score_sentiment)
workflow.add_node("creator", separate_creator_topic)
workflow.add_node("summary", generate_summary)
workflow.add_node("alerts", evaluate_alerts)
workflow.add_node("store_results", store_results)

workflow.set_entry_point("fetch")
workflow.add_conditional_edges("fetch", should_continue, {"store_results": "store_results", "next": "clean"})
workflow.add_conditional_edges("clean", should_continue, {"store_results": "store_results", "next": "topics"})
workflow.add_conditional_edges("topics", should_continue, {"store_results": "store_results", "next": "sentiment"})
workflow.add_conditional_edges("sentiment", should_continue, {"store_results": "store_results", "next": "creator"})
workflow.add_conditional_edges("creator", should_continue, {"store_results": "store_results", "next": "summary"})
workflow.add_conditional_edges("summary", should_continue, {"store_results": "store_results", "next": "alerts"})
workflow.add_conditional_edges("alerts", should_continue, {"store_results": "store_results", "next": "store_results"})
workflow.add_edge("store_results", END)

pipeline = workflow.compile()
