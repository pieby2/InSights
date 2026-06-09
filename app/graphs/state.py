from typing import TypedDict, List, Any, Dict

class InsightsState(TypedDict):
    video_id: str
    video_db_id: int
    user_id: int
    video_title: str
    
    raw_threads: List[Any]
    clean_comments: List[str]
    comment_metadata: List[Dict]
    
    topic_clusters: List[Dict]
    topic_sentiment: Dict[str, float]
    overall_sentiment: float
    creator_sentiment: Dict[str, Any]
    
    summary: str
    top_praises: List[str]
    top_complaints: List[str]
    top_requests: List[str]
    top_questions: List[str]
    
    alert_decisions: List[Dict]
    errors: List[str]
