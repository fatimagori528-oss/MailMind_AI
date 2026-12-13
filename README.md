# Smart Email Triage & Action Board

A beginner-friendly 3-hour MVP built with Python and Streamlit.

## 1. Requirements
- Python 3.10 or newer
- VS Code
- Internet connection for the first dependency installation

## 2. Open in VS Code
1. Extract the ZIP file.
2. Open VS Code.
3. Select File -> Open Folder.
4. Select the `smart_email_triage` folder.
5. Open Terminal -> New Terminal.

## 3. Create a virtual environment (recommended)

Windows PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

If activation is blocked, use Command Prompt:
```cmd
.venv\Scripts\activate.bat
```

macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 4. Install dependencies
```bash
python -m pip install -r requirements.txt
```

## 5. Run the project
```bash
streamlit run app.py
```
Your browser should open at http://localhost:8501.

## 6. Demo checklist
1. Click **Load Sample Inbox**.
2. Open Action Board.
3. Show the Alex login-crash follow-up merged into one ticket.
4. Show the refund request and extracted order ID.
5. Show urgency, sentiment, and SLA countdown.
6. Change a ticket to Draft Ready or Resolved.
7. Edit and save a reply draft.
8. Open Analytics and show category/priority charts.
9. Paste a new email to demonstrate ingestion.
10. Export the board to CSV.

## Important implementation notes
- Classification and sentiment are transparent keyword/rule-based NLP, not a trained machine-learning model.
- Duplicate/thread matching currently uses same sender plus normalized subject similarity. For a competition demo, also test a follow-up with a slightly changed subject.
- SLA timers are recalculated whenever the page reruns. Click the refresh button to update displayed countdowns.
- Data is stored in Streamlit session state for this MVP; refreshing/closing the app may reset it.
- No real Gmail/Outlook integration is used, consistent with the problem statement.
