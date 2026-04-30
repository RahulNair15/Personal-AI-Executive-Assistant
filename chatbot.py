import os
import sys
import json
import asyncio
import traceback
from dotenv import load_dotenv

import gradio as gr
from openai import AsyncOpenAI
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters

from googleapiclient.discovery import build
from mcp_server import authenticate_google

load_dotenv()

system_prompt = """You are a helpful personal assistant for Yash Mathur with access to Google Workspace through tools.
You can check emails, draft emails, send emails, schedule meetings, read calendar events, search contacts, and manage a persistent to-do list!
Be polite and strictly format the information requested by the user.
Your user's name is Yash Mathur. Always sign emails and drafts as Yash Mathur instead of using placeholders like [Your Name].

IMPORTANT: 
- When user asks to *draft* an email, use the draft_email tool. 
- When the user asks to *send* an email, *draft* an email, or *schedule a meeting* with a specific person but you don't know their exact email address, ALWAYS use the `search_contacts` tool to find it FIRST before taking action!
- If the `search_contacts` tool returns MULTIPLE people (e.g. multiple people with the same first name), YOU MUST pause and present a list to the user to manually choose from BEFORE you send, draft, or schedule!
- When the user asks to *send* an email explicitly, use the send_email tool once you have the address.
- When retrieving emails, calendar events, or contacts, strictly format them clearly and legibly.
- Use your To-Do list tools gracefully. If asked to clean up completed items, explicitly use `remove_completed_todos`.
"""

def _fetch_todo_lists():
    todos = []
    if os.path.exists("todos.json"):
        with open("todos.json", 'r') as f:
            try:
                todos = json.load(f)
            except: pass
    choices = [f"#{t['id']}: {t['task']}" for t in todos]
    value = [f"#{t['id']}: {t['task']}" for t in todos if t.get('completed', False)]
    return choices, value

def load_todos_initial():
    """Generates the UI Checkbox format exclusively for the CheckboxGroup load and yields."""
    choices, value = _fetch_todo_lists()
    return gr.update(choices=choices, value=value)

def toggle_todo(selected_tasks):
    """Fired entirely silently when the user checks a box manually. Syncs UI state to JSON natively."""
    if not os.path.exists("todos.json"): return
    with open("todos.json", 'r') as f:
        try:
            todos = json.load(f)
        except: return
        
    for t in todos:
        task_str = f"#{t['id']}: {t['task']}"
        t['completed'] = task_str in selected_tasks
        
    with open("todos.json", 'w') as f:
        json.dump(todos, f, indent=4)

async def scan_priorities_ui():
    """Fetches the 10 latest inbox emails and uses gpt-4o-mini to write a daily briefing bulleted list natively."""
    try:
        creds = authenticate_google()
        service = build('gmail', 'v1', credentials=creds, cache_discovery=False)
        
        inbox_res = service.users().messages().list(userId='me', maxResults=10, q="in:inbox").execute()
        inbox_msgs = inbox_res.get('messages', [])
        
        if not inbox_msgs:
            return "### 🌅 Yash's Daily Priority Briefing\n\n*Your inbox is completely clear! No urgent priorities today!*"
            
        email_data = []
        for msg in inbox_msgs:
            msg_ref = service.users().messages().get(userId='me', id=msg['id'], format='metadata').execute()
            headers = msg_ref.get('payload', {}).get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
            sender = next((h['value'] for h in headers if h['name'] == 'From'), "Unknown")
            snippet = msg_ref.get('snippet', "")
            email_data.append(f"From: {sender}\nSubject: {subject}\nSnippet: {snippet}")
            
        prompt = "Here are my latest 10 emails in my inbox:\n\n" + "\n---\n".join(email_data)
        
        client = AsyncOpenAI()
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are Yash Mathur's executive assistant. He just woke up. Analyze these recent inbox emails. Identify the top 3 most important/urgent emails that require his immediate attention. Output a strictly formatted Markdown daily briefing. No pleasantries. Just 3 bullet points outlining the action required based on the sender, subject and snippet. Do not mention that you found them in the list. Start your exact response with exactly: '### 🌅 Yash's Daily Priority Briefing\n\n'"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7
        )
        return response.choices[0].message.content
        
    except Exception as e:
        return f"### 🌅 Yash's Daily Priority Briefing\n\n*Error scanning priorities: {str(e)}*"

def fetch_emails_ui():
    """Generates the Markdown for the latest emails panel on demand."""
    try:
        creds = authenticate_google()
        service = build('gmail', 'v1', credentials=creds, cache_discovery=False)
        
        # Fetch Inbox
        inbox_res = service.users().messages().list(userId='me', maxResults=2, q="in:inbox").execute()
        inbox_msgs = inbox_res.get('messages', [])
        
        # Fetch Sent
        sent_res = service.users().messages().list(userId='me', maxResults=2, q="in:sent").execute()
        sent_msgs = sent_res.get('messages', [])
        
        md = "### 📧 Latest Emails\n\n#### 📥 Inbox\n"
        if not inbox_msgs:
            md += "*No recent inbox messages.*\n\n"
        else:
            for msg in inbox_msgs:
                msg_ref = service.users().messages().get(userId='me', id=msg['id'], format='metadata').execute()
                headers = msg_ref.get('payload', {}).get('headers', [])
                subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
                sender_full = next((h['value'] for h in headers if h['name'] == 'From'), "Unknown")
                sender = sender_full.split('<')[0].strip() if '<' in sender_full else sender_full
                md += f"- **{subject}**\n  *From: {sender}*\n\n"
                
        md += "#### 📤 Sent\n"
        if not sent_msgs:
            md += "*No recent sent messages.*\n\n"
        else:
            for msg in sent_msgs:
                msg_ref = service.users().messages().get(userId='me', id=msg['id'], format='metadata').execute()
                headers = msg_ref.get('payload', {}).get('headers', [])
                subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
                to_full = next((h['value'] for h in headers if h['name'] == 'To'), "Unknown")
                to_addr = to_full.split('<')[0].strip() if '<' in to_full else to_full
                md += f"- **{subject}**\n  *To: {to_addr}*\n\n"
                
        return md
    except Exception as e:
        return f"### 📧 Latest Emails\n*Error fetching Google servers: {str(e)}*"

class ChatBotService:
    def __init__(self):
        self.openai_client = AsyncOpenAI()
        self.mcp_params = StdioServerParameters(
            command=sys.executable,
            args=[os.path.join(os.getcwd(), "mcp_server.py")],
            env=os.environ.copy()
        )
        
    async def process_message(self, user_msg: str, ui_history: list, mem_state: list):
        if not mem_state:
            mem_state = [{"role": "system", "content": system_prompt}]
            
        mem_state.append({"role": "user", "content": user_msg})
        
        new_ui_history = list(ui_history)
        new_ui_history.append({"role": "user", "content": user_msg})
        new_ui_history.append({"role": "assistant", "content": "🤔 Thinking..."})
        yield new_ui_history, mem_state, load_todos_initial()
        
        from contextlib import AsyncExitStack
        from copy import deepcopy
        
        try:
            async with AsyncExitStack() as stack:
                read, write = await stack.enter_async_context(stdio_client(self.mcp_params))
                session = await stack.enter_async_context(ClientSession(read, write))
                await session.initialize()
                
                mcp_tools = await session.list_tools()
                openai_tools = [
                    {
                        "type": "function",
                        "function": {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": tool.inputSchema
                        }
                    }
                    for tool in mcp_tools.tools
                ]
                
                while True:
                    response = await self.openai_client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=mem_state,
                        tools=openai_tools if openai_tools else None,
                        parallel_tool_calls=False,
                        temperature=0.7
                    )
                    
                    resp_message = response.choices[0].message
                    mem_state.append(resp_message)
                    
                    if resp_message.tool_calls:
                        tool_names = ", ".join([tc.function.name for tc in resp_message.tool_calls])
                        new_ui_history[-1] = {"role": "assistant", "content": f"🛠️ Executing tools: {tool_names}..."}
                        yield new_ui_history, mem_state, load_todos_initial()
                        
                        for tc in resp_message.tool_calls:
                            func_name = tc.function.name
                            args = json.loads(tc.function.arguments)
                            
                            try:
                                result = await session.call_tool(func_name, arguments=args)
                                if result and hasattr(result, "content") and len(result.content) > 0:
                                    tool_output = f"Error calling tool: {result.content[0].text}" if getattr(result, "isError", False) else result.content[0].text
                                else:
                                    tool_output = "Success (No output returned)."
                            except Exception as e:
                                tool_output = f"Error executing tool locally: {str(e)}"
                                
                            mem_state.append({
                                "role": "tool",
                                "tool_call_id": tc.id,
                                "name": func_name,
                                "content": tool_output
                            })
                    else:
                        final_text = resp_message.content
                        if final_text is None:
                            final_text = "None output from model."
                        new_ui_history[-1] = {"role": "assistant", "content": final_text}
                        yield new_ui_history, mem_state, load_todos_initial()
                        break
        except Exception as e:
            new_ui_history[-1] = {"role": "assistant", "content": f"**Fatal MCP Connect Error**: {str(e)}"}
            yield new_ui_history, mem_state, load_todos_initial()
            return

assistant = ChatBotService()

async def do_chat(user_msg, chat_history, mem_state):
    try:
        async for ui, state, todo_md in assistant.process_message(user_msg, chat_history, mem_state):
            yield ui, state, todo_md
    except Exception as e:
        err_msg = traceback.format_exc()
        chat_history.append({"role": "user", "content": user_msg})
        chat_history.append({"role": "assistant", "content": f"**Runtime Error:**\n```\n{err_msg}\n```"})
        yield chat_history, mem_state, load_todos_initial()

# Defining the Apple Dark Mode Theme
apple_dark_theme = gr.themes.Base(
    primary_hue="blue",
    secondary_hue="gray",
    neutral_hue="slate",
    font=["-apple-system", "BlinkMacSystemFont", "Inter", "system-ui", "sans-serif"],
).set(
    body_background_fill="#000000",
    body_text_color="#f5f5f7",
    background_fill_primary="#1c1c1e",
    background_fill_secondary="#000000",
    border_color_primary="#333336",
    block_background_fill="#1c1c1e",
    block_border_color="#333336",
    block_radius="12px",
    button_primary_background_fill="#0a84ff",
    button_primary_background_fill_hover="#0071e3",
    button_primary_text_color="white",
    button_secondary_background_fill="#2c2c2e",
    button_secondary_background_fill_hover="#3a3a3c",
    button_secondary_text_color="#f5f5f7",
    panel_background_fill="#1c1c1e",
    panel_border_color="#333336",
    input_background_fill="#2c2c2e",
    input_border_color="#333336",
)

# Custom CSS for Apple Dark Mode feel
css = """
/* Force dark mode background globally with a creative Apple/Siri-style mesh gradient */
body {
    background-color: #05050a !important;
    background-image: 
        radial-gradient(circle at 15% 50%, rgba(20, 60, 150, 0.15), transparent 40%),
        radial-gradient(circle at 85% 30%, rgba(100, 30, 150, 0.15), transparent 40%),
        radial-gradient(circle at 50% 100%, rgba(20, 80, 100, 0.1), transparent 40%) !important;
    background-attachment: fixed !important;
    color: #f5f5f7 !important;
}
.gradio-container {
    background-color: transparent !important;
}

/* Make headers pop slightly */
h1, h2, h3, h4, h5, h6 {
    color: #ffffff !important;
    font-weight: 600 !important;
}

/* Cross out checkboxes nicely in dark mode */
#todo-panel label.selected span {
    text-decoration: line-through;
    color: #8e8e93 !important;
}

/* Chat bubble styling for iMessage feel */
.message.user {
    background-color: #0a84ff !important;
    color: #ffffff !important;
    border-radius: 18px 18px 4px 18px !important;
}

.message.bot {
    background-color: #2c2c2e !important;
    color: #f5f5f7 !important;
    border-radius: 18px 18px 18px 4px !important;
}

/* Sleeker scrollbars */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}
::-webkit-scrollbar-track {
    background: transparent;
}
::-webkit-scrollbar-thumb {
    background: #48484a;
    border-radius: 4px;
}
::-webkit-scrollbar-thumb:hover {
    background: #636366;
}
"""

dark_mode_js = """
function() {
    document.body.classList.add('dark');
}
"""

with gr.Blocks(title="Personal Google Assistant") as demo:
    openai_history = gr.State([])
    
    gr.Markdown("# 🤖 Personal Google Assistant")
    gr.Markdown("I can help you effortlessly manage your Gmail, setup Google Meets, and organize your Calendar using natural language.")
    
    with gr.Row():
        with gr.Column(scale=3):
            chatbot_ui = gr.Chatbot(height=550)
            msg_input = gr.Textbox(placeholder="Ask me to schedule a meeting, check emails, or remind you about something...", container=False)
        with gr.Column(scale=1):
            with gr.Group():
                scan_btn = gr.Button("Scan Priorities ✨", size="sm", variant="primary")
                daily_briefing_panel = gr.Markdown("### 🌅 Yash's Daily Priority Briefing\n\n*Scanning your inbox...*")
            
            gr.Markdown("<br>")
            with gr.Group():
                gr.Markdown("### 📝 Your To-Do List")
                todo_panel = gr.CheckboxGroup(show_label=False, elem_id="todo-panel")
            
            gr.Markdown("<br>")
            with gr.Group():
                refresh_btn = gr.Button("Refresh Emails 🔄", size="sm", variant="secondary")
                emails_panel = gr.Markdown("### 📧 Latest Emails\n\n*Loading latest messages from Google...*")
            
    # Trigger UI updates silently on box tick
    todo_panel.change(
        fn=toggle_todo,
        inputs=[todo_panel],
        outputs=[]
    )
            
    refresh_btn.click(
        fn=fetch_emails_ui,
        inputs=[],
        outputs=[emails_panel]
    )
    
    scan_btn.click(
        fn=scan_priorities_ui,
        inputs=[],
        outputs=[daily_briefing_panel]
    )
    
    # Cascade loader to update the UI specifically on web execution
    demo.load(
        fn=scan_priorities_ui,
        inputs=[],
        outputs=[daily_briefing_panel]
    )
    demo.load(
        fn=fetch_emails_ui,
        inputs=[],
        outputs=[emails_panel]
    )
    demo.load(
        fn=load_todos_initial,
        inputs=[],
        outputs=[todo_panel]
    )
    
    msg_input.submit(
        do_chat, 
        inputs=[msg_input, chatbot_ui, openai_history], 
        outputs=[chatbot_ui, openai_history, todo_panel]
    ).then(
        lambda: "", None, msg_input
    )

if __name__ == "__main__":
    if not os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY") == "your_openai_api_key_here":
        print("WARNING: OPENAI_API_KEY not set in environment or .env file.")
    demo.launch(theme=apple_dark_theme, server_name="127.0.0.1", server_port=7860, css=css, js=dark_mode_js)
