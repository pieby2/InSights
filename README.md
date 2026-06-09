# InSights

InSights is a powerful YouTube comment analysis platform designed to help creators and marketers understand audience sentiment at scale. By tracking YouTube channels, InSights automatically analyzes thousands of comments on new uploads, extracts topic clusters, and alerts you to sentiment drops, feature requests, and criticism before they escalate.

## Key Features

- **Automated Tracking**: Monitor multiple YouTube channels and automatically fetch new videos as they are published.
- **AI-Powered Sentiment Analysis**: Leverages LLMs (like Gemini/OpenAI) to score overall sentiment, separate creator-specific sentiment from topic sentiment, and extract actionable insights.
- **Topic Clustering**: Groups thousands of comments into distinct conversational themes.
- **Custom Alerts**: Configure rules to get notified when sentiment drops below a specific threshold or when feature requests spike.
- **Compare Channels & Videos**: Side-by-side comparison of different channels or multiple videos to see what content resonates best with the audience.
- **Rich Dashboard**: A beautiful, premium dark-mode interface built with FastAPI, Jinja2, and Vanilla CSS.

## Tech Stack

- **Backend**: FastAPI, Python 3.11+, SQLAlchemy, Asyncpg
- **AI/NLP**: LangGraph, LangChain
- **Frontend**: Jinja2 Templates, Vanilla CSS, Chart.js
- **Database**: PostgreSQL (or SQLite for local development)
- **Task Scheduling**: APScheduler

## Setup & Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/pieby2/InSights.git
   cd InSights
   ```

2. **Set up a virtual environment**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -e .
   ```

4. **Environment Configuration**
   Copy the example environment file and fill in your API keys (YouTube Data API v3 and Gemini/OpenAI):
   ```bash
   cp .env.example .env
   ```

5. **Run the Application**
   Start the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload
   ```

## Workflow

1. A background scheduler continuously polls YouTube for new videos on tracked channels.
2. When a new video is found, the system kicks off a LangGraph pipeline to fetch, clean, and analyze comments.
3. The results (Sentiment scores, Topic Clusters, Summaries) are saved to the database.
4. Users can view the aggregated insights on their dashboard, compare performance across videos, or download the full JSON reports.
