import streamlit as st
import pandas as pd
import re
import json
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from io import StringIO

st.set_page_config(page_title="Smart Email Triage", page_icon="📬", layout="wide")

# ---------- PROFESSIONAL UI THEME ----------
st.markdown("""
<style>

/* Main application background */
.stApp {
    background-color: #F4F7FB;
    color: #17243A;
}

/* Main content spacing */
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1450px;
}

/* Main headings */
h1 {
    color: #142B4A !important;
    font-weight: 800 !important;
    letter-spacing: -1px;
}

h2, h3 {
    color: #1D3557 !important;
    font-weight: 700 !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #142B4A, #203F68);
}

[data-testid="stSidebar"] * {
    color: #FFFFFF !important;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    padding: 20px;
    border-radius: 14px;
    box-shadow: 0 3px 12px rgba(20, 43, 74, 0.06);
}

[data-testid="stMetricLabel"] {
    color: #64748B !important;
    font-weight: 600;
}

[data-testid="stMetricValue"] {
    color: #142B4A !important;
    font-weight: 800;
}

/* Buttons */
.stButton > button,
.stDownloadButton > button {
    background: #2563EB;
    color: white !important;
    border: none;
    border-radius: 9px;
    padding: 0.55rem 1rem;
    font-weight: 600;
    transition: 0.2s ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: #1D4ED8;
    border: none;
    color: white !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
}

/* Input fields */
.stTextInput input,
.stTextArea textarea,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 9px;
    border-color: #CBD5E1;
}

/* Expanders / ticket cards */
[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    margin-bottom: 10px;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 10px;
    border-bottom: 1px solid #DCE4EF;
}

.stTabs [data-baseweb="tab"] {
    color: #475569;
    font-weight: 600;
    padding: 12px 18px;
}

.stTabs [aria-selected="true"] {
    color: #2563EB !important;
}

/* Data tables */
[data-testid="stDataFrame"] {
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

/* Dividers */
hr {
    border-color: #E2E8F0;
}

/* Alerts */
[data-testid="stAlert"] {
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# ---------- Configuration ----------
DEFAULT_SLA = {"Bug Reports": 4, "Refund Requests": 24, "General Inquiries": 48, "Spam": 1}
CATEGORIES = ["Bug Reports", "Refund Requests", "General Inquiries", "Spam"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]
STATUSES = ["New", "Draft Ready", "Ticket Created", "Resolved"]

def sample_emails():
    now = datetime.now()
    rows = [
        {"id":"E001","sender":"alex@gmail.com","subject":"App crashes when I log in","body":"URGENT! The app crashes every time I log in. This is blocking my work. Account ID: AC1021","received":(now-timedelta(hours=1)).isoformat(timespec="minutes")},
        {"id":"E002","sender":"alex@gmail.com","subject":"Re: App crashes when I log in","body":"Following up on my earlier email. The login crash is still happening. Please help urgently.","received":(now-timedelta(minutes=20)).isoformat(timespec="minutes")},
        {"id":"E003","sender":"maya@yahoo.com","subject":"Refund for order #ORD7781","body":"I was charged twice for order ORD7781. Please refund the extra payment. I am very frustrated.","received":(now-timedelta(hours=3)).isoformat(timespec="minutes")},
        {"id":"E004","sender":"sam@outlook.com","subject":"Question about delivery","body":"Hello, could you tell me how long standard delivery usually takes? Thanks!","received":(now-timedelta(hours=5)).isoformat(timespec="minutes")},
        {"id":"E005","sender":"promo@offers.biz","subject":"You won a free prize","body":"Congratulations! Click this link now to claim your free prize and win money!!!","received":(now-timedelta(hours=2)).isoformat(timespec="minutes")},
        {"id":"E006","sender":"riya@gmail.com","subject":"Payment page error","body":"The payment page shows an error and I cannot complete checkout. Please fix this ASAP. Order ID: ORD9920","received":(now-timedelta(hours=4)).isoformat(timespec="minutes")},
        {"id":"E007","sender":"john@gmail.com","subject":"Please update my account email","body":"Hi team, I would like to know how to change the email address linked to my account. Thank you.","received":(now-timedelta(hours=7)).isoformat(timespec="minutes")},
    ]
    return pd.DataFrame(rows)

def clean_subject(subject):
    s = (subject or "").lower().strip()
    s = re.sub(r"^(re|fw|fwd)\s*:\s*", "", s)
    return re.sub(r"[^a-z0-9 ]", "", s).strip()

def classify(body, subject):
    text = (str(subject) + " " + str(body)).lower()
    spam_words = ["winner", "claim your prize", "click this link", "make money fast", "lottery"]
    bug_words = ["bug", "crash", "error", "not working", "broken", "fails", "failed", "issue"]
    refund_words = ["refund", "charged twice", "money back", "payment reversal", "cancel order"]
    if any(w in text for w in spam_words):
        return "Spam", 0.96, "Spam-related phrases detected"
    if any(w in text for w in refund_words):
        return "Refund Requests", 0.93, "Refund/payment keywords detected"
    if any(w in text for w in bug_words):
        return "Bug Reports", 0.91, "Technical issue keywords detected"
    return "General Inquiries", 0.82, "No strong bug/refund/spam indicators"

def sentiment(body):
    t = str(body).lower()
    negative = ["angry", "frustrated", "terrible", "urgent", "unacceptable", "disappointed", "blocked", "cannot", "can't", "not working"]
    positive = ["thanks", "thank you", "great", "excellent", "happy", "appreciate", "please"]
    neg = sum(w in t for w in negative)
    pos = sum(w in t for w in positive)
    if neg > pos: return "Negative"
    if pos > neg: return "Positive"
    return "Neutral"

def urgency(body, category, received):
    t = str(body).lower()
    if any(w in t for w in ["critical", "production down", "all users", "security breach", "urgent", "blocking"]):
        return "Critical"
    if category == "Bug Reports" or any(w in t for w in ["asap", "immediately", "charged twice"]):
        return "High"
    if category == "Refund Requests":
        return "High"
    if category == "Spam":
        return "Low"
    return "Medium"

def extract_details(row):
    body = str(row.get("body", ""))
    combined = str(row.get("subject", "")) + " " + body
    order = re.search(r"\b(?:ORD|ORDER)[- ]?([A-Z0-9]{3,})\b", combined, re.I)
    account = re.search(r"\b(?:AC|ACCOUNT)[- ]?([A-Z0-9]{3,})\b", combined, re.I)
    summary = re.sub(r"\s+", " ", body).strip()
    if len(summary) > 115: summary = summary[:112] + "..."
    if "refund" in combined.lower() or "charged twice" in combined.lower():
        action = "Review payment and refund request"
    elif any(w in combined.lower() for w in ["crash", "error", "bug", "not working"]):
        action = "Investigate and resolve technical issue"
    else:
        action = "Respond to customer inquiry"
    return order.group(0) if order else (account.group(0) if account else "Not found"), summary, action

def process_emails(df, sla_hours):
    required = {"sender", "subject", "body"}
    if not required.issubset(set(df.columns)):
        raise ValueError("Input must contain sender, subject, and body columns.")
    df = df.copy()
    if "received" not in df.columns:
        df["received"] = datetime.now().isoformat(timespec="minutes")
    if "id" not in df.columns:
        df["id"] = [f"MAIL{i+1:03d}" for i in range(len(df))]
    results = []
    for _, row in df.iterrows():
        category, confidence, reason = classify(row["body"], row["subject"])
        priority = urgency(row["body"], category, row["received"])
        mood = sentiment(row["body"])
        reference, summary, action = extract_details(row)
        try:
            received = pd.to_datetime(row["received"]).to_pydatetime()
        except Exception:
            received = datetime.now()
        due = received + timedelta(hours=sla_hours.get(category, 48))
        results.append({
            "id": str(row["id"]), "sender": str(row["sender"]), "subject": str(row["subject"]),
            "body": str(row["body"]), "received": received, "category": category,
            "confidence": confidence, "reason": reason, "priority": priority,
            "sentiment": mood, "reference": reference, "summary": summary, "action": action,
            "due": due, "status": "New", "thread_count": 1,
            "reply": f"Hello,\n\nThank you for contacting our support team. We understand your concern regarding: {summary}\n\nOur team will review this and follow up with you. We appreciate your patience.\n\nRegards,\nSupport Team"
        })
    return pd.DataFrame(results)

def merge_duplicates(tickets):
    if tickets.empty: return tickets
    merged = []
    for _, ticket in tickets.sort_values("received").iterrows():
        match_index = None
        for i, old in enumerate(merged):
            same_sender = old["sender"].lower() == ticket["sender"].lower()
            a, b = clean_subject(old["subject"]), clean_subject(ticket["subject"])
            similar = SequenceMatcher(None, a, b).ratio() >= 0.72 or (a in b or b in a)
            if same_sender and similar:
                match_index = i
                break
        if match_index is None:
            merged.append(ticket.to_dict())
        else:
            old = merged[match_index]
            old["thread_count"] += 1
            old["body"] += "\n\n--- FOLLOW-UP EMAIL ---\n" + ticket["body"]
            old["received"] = min(old["received"], ticket["received"])
            old["due"] = min(old["due"], ticket["due"])
            # Escalate one level when a follow-up is detected.
            order = ["Low", "Medium", "High", "Critical"]
            old["priority"] = order[min(3, order.index(old["priority"]) + 1)]
            old["summary"] = (old["summary"][:85] + "... (follow-up received)") if len(old["summary"]) > 85 else old["summary"] + " (follow-up received)"
    return pd.DataFrame(merged)

def remaining(due):
    seconds = int((due - datetime.now()).total_seconds())
    if seconds < 0:
        seconds = abs(seconds)
        return f"OVERDUE by {seconds//3600}h {(seconds%3600)//60}m", True
    return f"{seconds//3600}h {(seconds%3600)//60}m left", False

if "tickets" not in st.session_state:
    st.session_state.tickets = pd.DataFrame()
if "loaded" not in st.session_state:
    st.session_state.loaded = False

# ---------- Sidebar ----------
st.sidebar.title("⚙️ Triage Settings")
st.sidebar.caption("Configure resolution SLA deadlines")
sla = {}
for cat, default in DEFAULT_SLA.items():
    sla[cat] = st.sidebar.number_input(f"{cat} (hours)", min_value=1, max_value=168, value=default, step=1)
st.sidebar.divider()
st.sidebar.caption("Demo mode • Rule-based NLP • No live mailbox connection")

# ---------- Header ----------

st.markdown("""
<div style="
    background: linear-gradient(110deg, #142B4A, #2563EB);
    padding: 28px;
    border-radius: 16px;
    margin-bottom: 22px;
">
    <h1 style="color:white !important; margin:0;">
        📬 Smart Email Triage
    </h1>
    <p style="color:#DBEAFE; margin:8px 0 0 0; font-size:16px;">
        Intelligent Support Management & Action Board
    </p>
    <p style="color:#BFDBFE; margin:5px 0 0 0; font-size:13px;">
        Classify • Prioritize • Track • Resolve
    </p>
</div>
""", unsafe_allow_html=True)

if not st.session_state.tickets.empty:
    df = st.session_state.tickets
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total tickets", len(df))
    c2.metric("Critical / High", int(df["priority"].isin(["Critical","High"]).sum()))
    c3.metric("Overdue", sum(remaining(x)[1] for x in df["due"]))
    c4.metric("Merged follow-ups", int((df["thread_count"]-1).sum()))
else:
    st.info("Load the sample inbox or add emails to start your triage dashboard.")

tab1, tab2, tab3 = st.tabs(["📥 Inbox & Import", "🗂️ Action Board", "📊 Analytics"])

with tab1:
    st.subheader("Bring emails into your inbox")
    a,b,c = st.columns([1,1,1])
    with a:
        if st.button("✨ Load Sample Inbox", use_container_width=True, type="primary"):
            raw = sample_emails()
            st.session_state.tickets = merge_duplicates(process_emails(raw, sla))
            st.success(f"Loaded {len(raw)} sample emails and created {len(st.session_state.tickets)} tickets.")
            st.rerun()
    with b:
        uploaded = st.file_uploader("Upload CSV or JSON", type=["csv","json"])
    with c:
        st.write("**Expected fields**")
        st.code("sender, subject, body\nreceived (optional)\nid (optional)", language="text")
    if uploaded is not None:
        try:
            if uploaded.name.lower().endswith(".csv"):
                raw_upload = pd.read_csv(uploaded)
            else:
                data = json.load(uploaded)
                raw_upload = pd.DataFrame(data if isinstance(data, list) else data.get("emails", []))
            if st.button("Process uploaded emails"):
                new_tickets = merge_duplicates(process_emails(raw_upload, sla))
                st.session_state.tickets = pd.concat([st.session_state.tickets, new_tickets], ignore_index=True)
                st.success(f"Processed {len(raw_upload)} emails.")
                st.rerun()
        except Exception as e:
            st.error(f"Could not read file: {e}")
    st.divider()
    st.subheader("Paste a customer email")
    with st.form("paste_email"):
        sender = st.text_input("Sender email", placeholder="customer@example.com")
        subject = st.text_input("Subject", placeholder="My order has a problem")
        body = st.text_area("Email content", height=130, placeholder="Paste the full customer email here...")
        submitted = st.form_submit_button("Analyze & add email", type="primary")
    if submitted:
        if not sender or not subject or not body:
            st.warning("Please fill in sender, subject, and email content.")
        else:
            raw_one = pd.DataFrame([{"id":f"MANUAL{len(st.session_state.tickets)+1:03d}","sender":sender,"subject":subject,"body":body,"received":datetime.now().isoformat(timespec="minutes")}])
            new_one = merge_duplicates(process_emails(raw_one, sla))
            st.session_state.tickets = pd.concat([st.session_state.tickets, new_one], ignore_index=True)
            st.success("Email analyzed and added.")
            st.rerun()

with tab2:
    st.subheader("Priority action board")
    if st.session_state.tickets.empty:
        st.info("No tickets yet. Load the sample inbox first.")
    else:
        filter_col1, filter_col2 = st.columns(2)
        with filter_col1:
            category_filter = st.multiselect("Filter category", CATEGORIES, default=CATEGORIES)
        with filter_col2:
            priority_filter = st.multiselect("Filter priority", PRIORITIES, default=PRIORITIES)
        tickets = st.session_state.tickets
        visible = tickets[tickets["category"].isin(category_filter) & tickets["priority"].isin(priority_filter)]
        priority_order = {"Critical":0,"High":1,"Medium":2,"Low":3}
        visible = visible.assign(_rank=visible["priority"].map(priority_order)).sort_values(["_rank","due"])
        for idx, ticket in visible.iterrows():
            timer, overdue = remaining(ticket["due"])
            heading = f"{'🔴' if ticket['priority'] in ['Critical','High'] else '🟡' if ticket['priority']=='Medium' else '⚪'} {ticket['priority']} · {ticket['subject']} · {ticket['sender']}"
            with st.expander(heading, expanded=(ticket["priority"] in ["Critical","High"])):
                left, right = st.columns([2,1])
                with left:
                    st.write(f"**Category:** {ticket['category']}  |  **Confidence:** {ticket['confidence']:.0%}")
                    st.write(f"**Sentiment:** {ticket['sentiment']}  |  **Reason:** {ticket['reason']}")
                    st.write(f"**Extracted ID:** {ticket['reference']}")
                    st.write(f"**Issue summary:** {ticket['summary']}")
                    st.write(f"**Suggested action:** {ticket['action']}")
                    st.write(f"**Thread messages:** {ticket['thread_count']}")
                    st.text_area("Email thread", value=ticket["body"], height=100, key=f"body_{idx}", disabled=True)
                with right:
                    st.markdown(f"**SLA:** {'🚨' if overdue else '⏳'} {timer}")
                    st.caption(f"Deadline: {ticket['due'].strftime('%d %b %Y, %I:%M %p')}")
                    new_status = st.selectbox("Workflow status", STATUSES, index=STATUSES.index(ticket["status"]), key=f"status_{idx}")
                    if new_status != ticket["status"]:
                        st.session_state.tickets.at[idx, "status"] = new_status
                    new_priority = st.selectbox("Adjust priority", PRIORITIES, index=PRIORITIES.index(ticket["priority"]), key=f"priority_{idx}")
                    if new_priority != ticket["priority"]:
                        st.session_state.tickets.at[idx, "priority"] = new_priority
                    reply = st.text_area("Editable reply draft", value=ticket["reply"], height=180, key=f"reply_{idx}")
                    if st.button("Save reply draft", key=f"save_{idx}"):
                        st.session_state.tickets.at[idx, "reply"] = reply
                        st.session_state.tickets.at[idx, "status"] = "Draft Ready"
                        st.success("Draft saved.")
        st.button("🔄 Refresh SLA countdowns", on_click=lambda: None)
        st.download_button("⬇️ Export ticket board as CSV", data=st.session_state.tickets.drop(columns=["body","reply"], errors="ignore").to_csv(index=False), file_name="triage_tickets.csv", mime="text/csv")

with tab3:
    st.subheader("Inbox insights")
    if st.session_state.tickets.empty:
        st.info("Load sample emails to see analytics.")
    else:
        data = st.session_state.tickets
        x,y = st.columns(2)
        with x:
            st.markdown("**Tickets by category**")
            st.bar_chart(data["category"].value_counts())
        with y:
            st.markdown("**Tickets by priority**")
            st.bar_chart(data["priority"].value_counts())
        st.markdown("**Workflow status**")
        st.bar_chart(data["status"].value_counts())
        st.markdown("**Ticket details**")
        st.dataframe(data[["id","sender","subject","category","priority","sentiment","thread_count","status"]], use_container_width=True, hide_index=True)

st.sidebar.divider()
if st.sidebar.button("🗑️ Clear all tickets"):
    st.session_state.tickets = pd.DataFrame()
    st.rerun()
