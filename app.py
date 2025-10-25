import streamlit as st
import requests
import json
from datetime import datetime
import pandas as pd
import mysql.connector
from mysql.connector import Error

st.set_page_config(page_title="Fact-Check Platform", page_icon="🔍", layout="wide")

# Hide Streamlit footer
st.markdown("""
<style>
.reportview-container .main footer {visibility: hidden;}
.stDeployButton {display:none;}
footer {visibility: hidden;}
#stDecoration {display:none;}
</style>
""", unsafe_allow_html=True)

# Database connection
@st.cache_resource
def init_db():
    try:
        conn = mysql.connector.connect(
            host=st.secrets["mysql"]["host"],
            user=st.secrets["mysql"]["user"],
            password=st.secrets["mysql"]["password"],
            database=st.secrets["mysql"]["database"]
        )
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS claims (
                id INT AUTO_INCREMENT PRIMARY KEY,
                text TEXT NOT NULL,
                evidence TEXT,
                category VARCHAR(50),
                timestamp DATETIME,
                upvotes INT DEFAULT 0,
                downvotes INT DEFAULT 0
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS votes (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50),
                claim_id INT,
                vote_type VARCHAR(10),
                UNIQUE(username, claim_id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS discussions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                claim_id INT,
                text TEXT,
                timestamp DATETIME
            )
        """)
        
        conn.commit()
        return conn
    except Error as e:
        st.warning(f"Database connection failed: {e}. Using session storage.")
        return None

# Initialize session state (fallback storage)
if 'current_user' not in st.session_state:
    st.session_state.current_user = None
if 'claims' not in st.session_state:
    st.session_state.claims = []
if 'users' not in st.session_state:
    st.session_state.users = {}
if 'user_votes' not in st.session_state:
    st.session_state.user_votes = {}
if 'discussions' not in st.session_state:
    st.session_state.discussions = {}

conn = init_db()

def get_claims():
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM claims ORDER BY timestamp DESC")
        return cursor.fetchall()
    return st.session_state.claims

def add_claim(text, evidence, category):
    if conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO claims (text, evidence, category, timestamp) VALUES (%s, %s, %s, %s)",
            (text, evidence, category, datetime.now())
        )
        conn.commit()
        return cursor.lastrowid
    else:
        new_claim = {
            'id': len(st.session_state.claims) + 1,
            'text': text,
            'evidence': evidence,
            'category': category,
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M"),
            'upvotes': 0,
            'downvotes': 0
        }
        st.session_state.claims.append(new_claim)
        return new_claim['id']

def check_user_vote(username, claim_id):
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT vote_type FROM votes WHERE username = %s AND claim_id = %s", (username, claim_id))
        result = cursor.fetchone()
        return result[0] if result else None
    else:
        user_votes = st.session_state.user_votes.get(username, {})
        return user_votes.get(f"{claim_id}_vote")

def add_vote(username, claim_id, vote_type):
    if conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO votes (username, claim_id, vote_type) VALUES (%s, %s, %s)",
            (username, claim_id, vote_type)
        )
        if vote_type == 'up':
            cursor.execute("UPDATE claims SET upvotes = upvotes + 1 WHERE id = %s", (claim_id,))
        else:
            cursor.execute("UPDATE claims SET downvotes = downvotes + 1 WHERE id = %s", (claim_id,))
        conn.commit()
    else:
        if username not in st.session_state.user_votes:
            st.session_state.user_votes[username] = {}
        st.session_state.user_votes[username][f"{claim_id}_vote"] = vote_type
        
        for claim in st.session_state.claims:
            if claim['id'] == claim_id:
                if vote_type == 'up':
                    claim['upvotes'] += 1
                else:
                    claim['downvotes'] += 1
                break

def verify_user(username, password):
    if conn:
        cursor = conn.cursor()
        cursor.execute("SELECT username FROM users WHERE username = %s AND password = %s", (username, password))
        return cursor.fetchone() is not None
    else:
        return username in st.session_state.users and st.session_state.users[username] == password

def create_user(username, password):
    if conn:
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            conn.commit()
            return True
        except mysql.connector.IntegrityError:
            return False
    else:
        if username not in st.session_state.users:
            st.session_state.users[username] = password
            st.session_state.user_votes[username] = {}
            return True
        return False

def get_discussions(claim_id):
    if conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM discussions WHERE claim_id = %s ORDER BY timestamp", (claim_id,))
        return cursor.fetchall()
    else:
        return st.session_state.discussions.get(claim_id, [])

def add_discussion(claim_id, text):
    if conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO discussions (claim_id, text, timestamp) VALUES (%s, %s, %s)",
            (claim_id, text, datetime.now())
        )
        conn.commit()
    else:
        if claim_id not in st.session_state.discussions:
            st.session_state.discussions[claim_id] = []
        new_comment = {
            'text': text,
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        st.session_state.discussions[claim_id].append(new_comment)

def check_claim_with_api(claim_text):
    """Check claim using NewsAPI for related articles"""
    try:
        api_key = st.secrets.get("newsapi_key", "demo_key")
        url = f"https://newsapi.org/v2/everything?q={claim_text}&sortBy=relevancy&apiKey={api_key}"
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            return data.get('articles', [])[:3]
    except:
        pass
    return []

def get_sentiment_score(text):
    """Simple sentiment analysis (mock implementation)"""
    positive_words = ['true', 'verified', 'confirmed', 'accurate', 'reliable']
    negative_words = ['false', 'fake', 'misleading', 'incorrect', 'unverified']
    
    text_lower = text.lower()
    pos_count = sum(1 for word in positive_words if word in text_lower)
    neg_count = sum(1 for word in negative_words if word in text_lower)
    
    if pos_count > neg_count:
        return "Positive"
    elif neg_count > pos_count:
        return "Negative"
    return "Neutral"

# Login System
if st.session_state.current_user is None:
    st.title("🔍 Login to Fact-Check Platform")
    
    tab1, tab2 = st.tabs(["Login", "Register"])
    
    with tab1:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            login_btn = st.form_submit_button("Login")
            
            if login_btn and username and password:
                if verify_user(username, password):
                    st.session_state.current_user = username
                    st.success(f"Welcome back, {username}!")
                    st.rerun()
                else:
                    st.error("Invalid credentials")
    
    with tab2:
        with st.form("register_form"):
            new_username = st.text_input("Choose Username")
            new_password = st.text_input("Choose Password", type="password")
            register_btn = st.form_submit_button("Register")
            
            if register_btn and new_username and new_password:
                if create_user(new_username, new_password):
                    st.success("Account created! Please login.")
                else:
                    st.error("Username already exists")
else:
    st.title("🔍 Crowd-Powered Fact-Checking Platform")
    st.markdown("*Verify claims through community collaboration and evidence*")
    
    # Sidebar
    st.sidebar.header(f"Welcome, {st.session_state.current_user}")
    if st.sidebar.button("Logout"):
        st.session_state.current_user = None
        st.rerun()
    
    st.sidebar.header("Navigation")
    page = st.sidebar.selectbox("Choose a page", ["Submit Claim", "Browse Claims", "Discussions"])

    if page == "Submit Claim":
        st.header("Submit a New Claim")
        
        with st.form("claim_form"):
            claim_text = st.text_area("Enter the claim to fact-check:", height=100)
            evidence = st.text_area("Provide supporting evidence (URLs, sources):", height=80)
            category = st.selectbox("Category", ["Politics", "Health", "Technology", "Science", "Other"])
            
            submitted = st.form_submit_button("Submit Claim")
            
            if submitted and claim_text:
                # Check with external API
                related_articles = check_claim_with_api(claim_text)
                
                claim_id = add_claim(claim_text, evidence, category)
                
                st.success("Claim submitted successfully!")
                
                if related_articles:
                    st.subheader("Related News Articles Found:")
                    for article in related_articles:
                        with st.expander(f"📰 {article.get('title', 'No title')[:100]}..."):
                            st.write(f"**Source:** {article.get('source', {}).get('name', 'Unknown')}")
                            st.write(f"**Description:** {article.get('description', 'No description')}")
                            if article.get('url'):
                                st.write(f"**Link:** {article['url']}")

    elif page == "Browse Claims":
        st.header("Browse and Vote on Claims")
        
        claims = get_claims()
        if not claims:
            st.info("No claims submitted yet. Be the first to submit one!")
        else:
            # Filter options
            col1, col2 = st.columns(2)
            with col1:
                category_filter = st.selectbox("Filter by category", ["All"] + ["Politics", "Health", "Technology", "Science", "Other"])
            with col2:
                sort_by = st.selectbox("Sort by", ["Newest", "Most Upvoted", "Most Controversial"])
            
            # Filter and sort claims
            filtered_claims = claims
            if category_filter != "All":
                filtered_claims = [c for c in filtered_claims if c['category'] == category_filter]
            
            if sort_by == "Most Upvoted":
                filtered_claims = sorted(filtered_claims, key=lambda x: x['upvotes'], reverse=True)
            elif sort_by == "Most Controversial":
                filtered_claims = sorted(filtered_claims, key=lambda x: abs(x['upvotes'] - x['downvotes']), reverse=True)
            else:  # Newest
                filtered_claims = sorted(filtered_claims, key=lambda x: x['timestamp'], reverse=True)
            
            # Display claims
            for claim in filtered_claims:
                with st.container():
                    st.markdown("---")
                    
                    col1, col2, col3 = st.columns([3, 1, 1])
                    
                    with col1:
                        st.subheader(f"Claim #{claim['id']}")
                        st.write(claim['text'])
                        st.caption(f"Category: {claim['category']} | Submitted: {claim['timestamp']}")
                        
                        if claim['evidence']:
                            with st.expander("View Evidence"):
                                st.write(claim['evidence'])
                    
                    with col2:
                        user_vote = check_user_vote(st.session_state.current_user, claim['id'])
                        
                        if user_vote is None:
                            col_up, col_down = st.columns(2)
                            with col_up:
                                if st.button(f"👍 {claim['upvotes']}", key=f"up_{claim['id']}"):
                                    add_vote(st.session_state.current_user, claim['id'], 'up')
                                    st.rerun()
                            with col_down:
                                if st.button(f"👎 {claim['downvotes']}", key=f"down_{claim['id']}"):
                                    add_vote(st.session_state.current_user, claim['id'], 'down')
                                    st.rerun()
                        else:
                            st.write(f"👍 {claim['upvotes']}")
                            st.write(f"👎 {claim['downvotes']}")
                            st.caption(f"You voted: {'👍' if user_vote == 'up' else '👎'}")
                    
                    with col3:
                        credibility_score = claim['upvotes'] - claim['downvotes']
                        if credibility_score > 5:
                            st.success("✅ Likely True")
                        elif credibility_score < -5:
                            st.error("❌ Likely False")
                        else:
                            st.warning("⚠️ Under Review")
                        
                        st.metric("Credibility", credibility_score)

    elif page == "Discussions":
        st.header("Community Discussions")
        
        claims = get_claims()
        if not claims:
            st.info("No claims to discuss yet.")
        else:
            claim_options = {f"Claim #{c['id']}: {c['text'][:50]}...": c['id'] for c in claims}
            selected_claim_text = st.selectbox("Select a claim to discuss:", list(claim_options.keys()))
            selected_claim_id = claim_options[selected_claim_text]
            
            selected_claim = next(c for c in claims if c['id'] == selected_claim_id)
            
            st.subheader(f"Discussion for Claim #{selected_claim_id}")
            st.write(f"**Claim:** {selected_claim['text']}")
            
            # Display existing discussions
            discussions = get_discussions(selected_claim_id)
            
            if discussions:
                st.subheader("Comments:")
                for i, comment in enumerate(discussions):
                    with st.container():
                        st.markdown(f"**Comment #{i+1}** - {comment['timestamp']}")
                        st.write(comment['text'])
                        sentiment = get_sentiment_score(comment['text'])
                        if sentiment == "Positive":
                            st.success(f"Sentiment: {sentiment}")
                        elif sentiment == "Negative":
                            st.error(f"Sentiment: {sentiment}")
                        else:
                            st.info(f"Sentiment: {sentiment}")
                        st.markdown("---")
            
            # Add new comment
            st.subheader("Add Your Comment:")
            with st.form(f"comment_form_{selected_claim_id}"):
                comment_text = st.text_area("Your analysis or additional evidence:", height=100)
                submit_comment = st.form_submit_button("Post Comment")
                
                if submit_comment and comment_text:
                    add_discussion(selected_claim_id, comment_text)
                    st.success("Comment added!")
                    st.rerun()

