import os.path
import base64
import json
import datetime
from email.message import EmailMessage

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from mcp.server.fastmcp import FastMCP

# Define required scopes
SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/contacts.readonly'
]

# Create FastMCP instance
mcp = FastMCP("GoogleWorkspace")

def authenticate_google():
    """Handles Google OAuth2 authentication flow."""
    if not os.path.exists('token.json'):
         raise FileNotFoundError(
            "Missing 'token.json'. Please run 'python auth.py' first to authenticate your Google Account."
        )
    
    creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
            
    return creds

@mcp.tool()
def get_latest_emails(max_results: int = 5, category: str = "inbox") -> str:
    """Gets the most recent emails from Gmail.
    
    Args:
        max_results: Maximum number of emails to retrieve (default: 5)
        category: Which folder to check: 'inbox', 'sent', etc. (default: 'inbox')
    """
    creds = authenticate_google()
    service = build('gmail', 'v1', credentials=creds, cache_discovery=False)
    
    query = f"in:{category}"
    results = service.users().messages().list(userId='me', maxResults=max_results, q=query).execute()
    messages = results.get('messages', [])
    
    if not messages:
        return f"No recent messages found in {category}."
    
    email_summaries = []
    for msg in messages:
        msg_ref = service.users().messages().get(userId='me', id=msg['id'], format='metadata').execute()
        headers = msg_ref.get('payload', {}).get('headers', [])
        
        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), "No Subject")
        sender = next((h['value'] for h in headers if h['name'] == 'From'), "Unknown Sender")
        snippet = msg_ref.get('snippet', "")
        
        email_summaries.append(f"Folder: {category.upper()}\nFrom: {sender}\nSubject: {subject}\nSnippet: {snippet}")
        
    return "\n---\n".join(email_summaries)

def _create_rfc2822_message(to: str, subject: str, body: str) -> dict:
    """Helper formatting string email text into base64 RFC2822 payload."""
    message = EmailMessage()
    message.set_content(body)
    message['To'] = to
    message['From'] = 'me' # Authenticated user email will replace this
    message['Subject'] = subject
    encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    return {'raw': encoded_message}

@mcp.tool()
def draft_email(to: str, subject: str, body: str) -> str:
    """Creates a draft email in your Gmail drafts folder. DO NOT confuse with send_email. Use this if the user asks to save it for later or just 'draft' something.
    
    Args:
        to: Email address of the recipient
        subject: Subject line 
        body: Plain text content of the email
    """
    creds = authenticate_google()
    service = build('gmail', 'v1', credentials=creds, cache_discovery=False)
    raw_msg = _create_rfc2822_message(to, subject, body)
    draft = service.users().drafts().create(userId='me', body={'message': raw_msg}).execute()
    return f"Success! Draft created in Gmail with Draft ID: {draft['id']}"

@mcp.tool()
def send_email(to: str, subject: str, body: str) -> str:
    """Sends an email directly. USE WITH CAUTION. Ensures the user actually wanted to send it off immediately.
    
    Args:
        to: Email address of the recipient
        subject: Subject line
        body: Plain text content of the email
    """
    creds = authenticate_google()
    service = build('gmail', 'v1', credentials=creds, cache_discovery=False)
    raw_msg = _create_rfc2822_message(to, subject, body)
    sent_message = service.users().messages().send(userId='me', body=raw_msg).execute()
    return f"Success! Email sent. Message ID: {sent_message['id']}"

@mcp.tool()
def schedule_meeting(summary: str, attendees: list[str], start_time_iso: str, end_time_iso: str) -> str:
    """Schedules a video meeting in Google Calendar.
    
    Args:
        summary: Title/subject of the meeting
        attendees: List of email address strings for people to invite 
        start_time_iso: ISO-8601 formatted datetime string for start time (e.g., '2026-03-30T10:00:00Z')
        end_time_iso: ISO-8601 formatted datetime string for end time
    """
    creds = authenticate_google()
    service = build('calendar', 'v3', credentials=creds, cache_discovery=False)
    event_body = {
        'summary': summary,
        'start': {
            'dateTime': start_time_iso,
        },
        'end': {
            'dateTime': end_time_iso,
        },
        'attendees': [{'email': email} for email in attendees],
        # Optionally auto-create meet link
        'conferenceData': {
            'createRequest': {
                'requestId': f"meet_{start_time_iso}",
                'conferenceSolutionKey': {'type': 'hangoutsMeet'}
            }
        }
    }
    event = service.events().insert(
        calendarId='primary', 
        body=event_body,
        conferenceDataVersion=1 # Required to actually generate the meet link
    ).execute()
    
    html_link = event.get('htmlLink', '')
    meet_link = event.get('hangoutLink', '')
    
    return f"Success! Event '{summary}' scheduled. Calendar Link: {html_link} | Meet Link: {meet_link}"

@mcp.tool()
def get_calendar_events(max_events: int = 10) -> str:
    """Gets the upcoming events from your Google Calendar.
    
    Args:
        max_events: The maximum number of upcoming events to return (default: 10)
    """
    creds = authenticate_google()
    service = build('calendar', 'v3', credentials=creds, cache_discovery=False)
    
    now = datetime.datetime.utcnow().isoformat() + 'Z'  # 'Z' indicates UTC time
    events_result = service.events().list(
        calendarId='primary', timeMin=now,
        maxResults=max_events, singleEvents=True,
        orderBy='startTime').execute()
        
    events = events_result.get('items', [])
    
    if not events:
        return "No upcoming events found."
        
    output = []
    for event in events:
        start = event['start'].get('dateTime', event['start'].get('date'))
        end = event['end'].get('dateTime', event['end'].get('date'))
        title = event.get('summary', 'No Title')
        link = event.get('htmlLink', '')
        output.append(f"- **{title}**\n  Start: {start}\n  End: {end}\n  Link: {link}")
        
    return "\n\n".join(output)

@mcp.tool()
def search_contacts(query: str = "") -> str:
    """Searches your Google Contacts (People API) for email addresses and phone numbers.
    If query is empty, it returns the first 10 connections.
    
    Args:
        query: Name or email to search for. Leave blank to list all recent connections.
    """
    creds = authenticate_google()
    service = build('people', 'v1', credentials=creds, cache_discovery=False)
    
    try:
        if not query:
            results = service.people().connections().list(
                resourceName='people/me',
                pageSize=10,
                personFields='names,emailAddresses,phoneNumbers').execute()
            connections = results.get('connections', [])
        else:
            results = service.people().searchContacts(
                query=query,
                readMask='names,emailAddresses,phoneNumbers').execute()
            connections = results.get('results', [])
    except Exception as e:
        return f"Error connecting to People API: {str(e)}"
        
    if not connections:
        return f"No contacts found matching '{query}'." if query else "No connections found."
        
    output = []
    for person_wrapper in connections:
        # searchContacts wraps the person in `person` key, connections directly has that structure
        person = person_wrapper.get('person') if 'person' in person_wrapper else person_wrapper
        
        names = person.get('names', [])
        name = names[0].get('displayName') if names else 'No Name'
        
        emails = person.get('emailAddresses', [])
        email_str = ", ".join([e.get('value', '') for e in emails]) if emails else 'No Email'
        
        phones = person.get('phoneNumbers', [])
        phone_str = ", ".join([p.get('value', '') for p in phones]) if phones else 'No Phone'
        
        output.append(f"Name: {name} | Email: {email_str} | Phone: {phone_str}")
        
    if len(connections) > 1 and query:
        return "CRITICAL SYSTEM HALT: Multiple people matched this search. YOU ARE STRICTLY FORBIDDEN FROM SENDING OR DRAFTING AN EMAIL until you ask the user which exact person they meant. Here are the options:\n\n" + "\n".join(output)
        
    return "\n".join(output)

# --- To Do List Features ---
TODO_FILE = 'todos.json'

def _load_todos():
    if not os.path.exists(TODO_FILE):
        return []
    with open(TODO_FILE, 'r') as f:
        try:
            stored = json.load(f)
            # Retroactively add `completed` boolean to legacy array tasks
            for t in stored:
                if 'completed' not in t:
                    t['completed'] = False
            return stored
        except json.JSONDecodeError:
            return []

def _save_todos(todos):
    with open(TODO_FILE, 'w') as f:
        json.dump(todos, f, indent=4)

@mcp.tool()
def add_todo(task: str) -> str:
    """Adds a new task to your To-Do list and Reminders."""
    todos = _load_todos()
    new_id = 1 if not todos else max([t['id'] for t in todos]) + 1
    todos.append({'id': new_id, 'task': task, 'completed': False})
    _save_todos(todos)
    return f"Success! Added '{task}' (ID: {new_id}) to your To-Do list."

@mcp.tool()
def remove_todo(task_id: int) -> str:
    """Crosses off and removes a task from your To-Do list using its ID number."""
    todos = _load_todos()
    filtered = [t for t in todos if t['id'] != task_id]
    if len(filtered) == len(todos):
        return f"Error: No task found with ID {task_id}."
    _save_todos(filtered)
    return f"Success! Task {task_id} marked as complete and removed."

@mcp.tool()
def list_todos() -> str:
    """Retrieves all current tasks on the To-Do list."""
    todos = _load_todos()
    if not todos:
        return "Your to-do list is completely empty!"
    return "\n".join([f"[{'X' if t['completed'] else ' '}] [{t['id']}] {t['task']}" for t in todos])

@mcp.tool()
def remove_completed_todos() -> str:
    """Scans the local To-Do list and permanently deletes exclusively the tasks marked as physically completed."""
    todos = _load_todos()
    filtered = [t for t in todos if not t['completed']]
    deleted_count = len(todos) - len(filtered)
    if deleted_count == 0:
        return "No tasks are currently checked off/completed."
    _save_todos(filtered)
    return f"Success! Swept list and removed {deleted_count} completed tasks."

if __name__ == "__main__":
    # Start the FastMCP default server using stdio
    mcp.run()
