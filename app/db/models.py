from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    display_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class Channel(Base):
    __tablename__ = "channels"
    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(String, unique=True, index=True)
    channel_handle = Column(String, unique=True, index=True)
    channel_title = Column(String)
    thumbnail_url = Column(String)
    subscriber_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class TrackedChannel(Base):
    __tablename__ = "tracked_channels"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    channel_id = Column(Integer, ForeignKey("channels.id"))
    
    user = relationship("User")
    channel = relationship("Channel")

class Video(Base):
    __tablename__ = "videos"
    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(Integer, ForeignKey("channels.id"))
    video_id = Column(String, unique=True, index=True)
    title = Column(String)
    thumbnail_url = Column(String)
    published_at = Column(DateTime)
    status = Column(String, default="pending") # pending, analyzing, done, failed
    comment_count = Column(Integer, default=0)
    view_count = Column(Integer, default=0)
    
    channel = relationship("Channel")
    insights = relationship("VideoInsight", back_populates="video")

class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    status = Column(String)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class TopicCluster(Base):
    __tablename__ = "topic_clusters"
    id = Column(Integer, primary_key=True, index=True)
    analysis_run_id = Column(Integer, ForeignKey("analysis_runs.id"))
    label = Column(String)
    comment_count = Column(Integer)
    avg_sentiment = Column(Float)
    representative_comments = Column(JSON)

class VideoInsight(Base):
    __tablename__ = "video_insights"
    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"))
    analysis_run_id = Column(Integer, ForeignKey("analysis_runs.id"))
    overall_sentiment = Column(Float)
    creator_sentiment = Column(Float)
    topic_sentiment = Column(JSON)
    summary_text = Column(Text)
    top_praises = Column(JSON)
    top_complaints = Column(JSON)
    top_requests = Column(JSON)
    top_questions = Column(JSON)
    comment_texts = Column(JSON, default=list)
    analyzed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    video = relationship("Video", back_populates="insights")

class AlertRule(Base):
    __tablename__ = "alert_rules"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    rule_type = Column(String)
    threshold = Column(Float)
    importance_level = Column(String)
    is_active = Column(Boolean, default=True)

class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    video_id = Column(Integer, ForeignKey("videos.id"))
    alert_rule_id = Column(Integer, ForeignKey("alert_rules.id"))
    signal_type = Column(String)
    importance = Column(String)
    title = Column(String)
    message = Column(Text)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
