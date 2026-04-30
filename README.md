# 🤖 Personal AI Executive Assistant

A sleek, natural-language-powered Personal Assistant built with Python, Gradio, and the Model Context Protocol (MCP). This assistant securely connects to your Google Workspace to help you manage your inbox, calendar, contacts, and daily tasks entirely through conversational AI.

It features a custom Apple-inspired dark mode UI with a dynamic mesh gradient background, iMessage-style chat bubbles, and an integrated local To-Do list.

---

## ✨ Features

- **🌅 Daily Priority Briefing:** Scans your latest unread emails and generates a summarized, prioritized list of action items so you know exactly what needs your attention first.
- **📧 Full Gmail Integration:** Ask the assistant to check your inbox, search for specific threads, draft emails, or send them directly on your behalf.
- **📅 Google Calendar Management:** Retrieve upcoming events or schedule new Google Meets with your contacts instantly.
- **👥 Smart Contact Search:** Need to email someone but don't know their address? The AI automatically queries your Google Contacts (People API) to find the right address before drafting or sending.
- **📝 Persistent To-Do List:** Manage a local, persistent task list right in the UI. Add tasks, mark them as complete, and sweep away finished items using natural language.

## 🛠️ Tech Stack

- **Frontend:** [Gradio](https://gradio.app/) 6.0 (Custom CSS / Apple Dark Mode Theme)
- **AI Brain:** OpenAI (`gpt-4o-mini`) via Async API
- **Tool Routing:** Anthropic's Model Context Protocol (MCP) using `FastMCP`
- **Integrations:** Google Workspace APIs (Gmail, Calendar, People)

---

## 🚀 Getting Started

Follow these instructions to set up the project on your local machine.

### 1. Prerequisites
- Python 3.10+
- An OpenAI API Key
- A Google Cloud Project with the following APIs enabled:
  - Gmail API
  - Google Calendar API
  - Google People API

### 2. Setup your Google Cloud OAuth Credentials
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a project and enable the APIs listed above.
3. Configure the **OAuth Consent Screen** (add your email as a "Test user").
4. Go to **Credentials** -> **Create Credentials** -> **OAuth client ID** (Choose "Desktop app").
5. Download the JSON file and rename it exactly to `credentials.json`.
6. Place `credentials.json` in the root folder of this project.

### 3. Installation
Clone the repository and set up a Python virtual environment:

```powershell
# Clone the repository
git clone <your-repo-url>
cd <your-repo-folder>

# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\activate   # (On Windows)
# source .venv/bin/activate # (On Mac/Linux)

# Install the required dependencies
pip install -r requirements.txt
```

### 4. Environment Variables
Create a file named `.env` in the root of the project and add your OpenAI API key:

```env
OPENAI_API_KEY=your_openai_api_key_here
```

---

## 🔐 Authentication & Usage

### Step 1: Authenticate with Google
Before you can use the assistant, you need to grant it access to your Google account. Run the authentication script:

```powershell
python auth.py
```
This will open a browser window asking you to log into your Google Account. Once successful, a `token.json` file will be generated in your folder. The assistant will use this token securely.

### Step 2: Start the Assistant
Run the main application script:

```powershell
python chatbot.py
```
The terminal will display a local URL (usually `http://127.0.0.1:7860`). Open that link in your web browser to access your Personal Assistant Dashboard!

---

## ⚠️ Security Note
**Never upload your secrets!** 
Ensure that `.env`, `credentials.json`, `token.json`, and `todos.json` are added to your `.gitignore` file. These files contain sensitive access tokens and personal API keys.
