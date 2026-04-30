import os
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/calendar.events',
    'https://www.googleapis.com/auth/contacts.readonly'
]

def main():
    print("Welcome to Google Workspace Authentication!")
    print("This will open a browser window to authenticate your account.")
    print("The resulting token.json will be saved here for the MCP server to use.\n")
    
    if os.path.exists('token.json'):
        # Forcing a re-authentication to grab new scopes
        os.remove('token.json')
        print("Note: Removed old token.json to authenticate newly added Google Permissions.\n")
    
    if not os.path.exists('credentials.json'):
        print("ERROR: Missing 'credentials.json'.")
        print("Please download your OAuth 2.0 Client credentials from Google Cloud Console.")
        print("Save it precisely as 'credentials.json' in this folder and run this script again.")
        return

    flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
    creds = flow.run_local_server(port=0)
    
    with open('token.json', 'w') as token:
        token.write(creds.to_json())
        
    print("\nSuccess! Token saved as token.json.")
    print("You can now safely run the chatbot.")

if __name__ == "__main__":
    main()
