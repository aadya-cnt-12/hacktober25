# Crowd-Powered Fact-Checking Platform

A Streamlit-based platform for community-driven fact-checking and misinformation detection.

## Features

- **Submit Claims**: Users can submit news snippets or claims for verification
- **Community Voting**: Upvote/downvote claims based on credibility
- **Evidence Tracking**: Attach supporting evidence and sources
- **Discussion Threads**: Community discussions with sentiment analysis
- **News Integration**: Automatic related article fetching via NewsAPI
- **Categorization**: Organize claims by topic (Politics, Health, Technology, etc.)

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Get a free NewsAPI key from https://newsapi.org/ and add it to `.streamlit/secrets.toml`

3. Run the application:
```bash
streamlit run app.py
```

## Usage

1. **Submit Claim**: Navigate to "Submit Claim" to add new claims for fact-checking
2. **Browse Claims**: View all claims, vote on credibility, and see community consensus
3. **Discussions**: Participate in community discussions about specific claims

## APIs Used

- **NewsAPI**: Fetches related news articles for submitted claims
- **Built-in Sentiment Analysis**: Analyzes comment sentiment for discussion moderation

The platform works offline with mock data if no API keys are provided."# Hacktober_2025" 
# hacktober25
