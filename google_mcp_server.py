import os
import base64
from email.message import EmailMessage
from typing import Any, Dict, Sequence, List, Optional
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Scopes needed for Sheets creation, Drive permissions, and Gmail sending
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",        # to change sharing/permissions
    "https://www.googleapis.com/auth/gmail.send",
]

CLIENT_SECRET = "client_secret.json"
TOKEN_FILE = "token.json"


def get_creds(client_secret_path: str = CLIENT_SECRET, token_path: str = TOKEN_FILE, scopes: Sequence[str] = SCOPES) -> Credentials:
    creds: Optional[Credentials] = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(client_secret_path):
                raise FileNotFoundError(f"Missing OAuth client file: {client_secret_path}")
            flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, scopes)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return creds


def create_spreadsheet(title: str, creds: Credentials) -> Dict[str, Any]:
    """Create an empty spreadsheet and return the API response (contains spreadsheetId and spreadsheetUrl)."""
    sheets_service = build("sheets", "v4", credentials=creds)
    spreadsheet_body = {
        "properties": {"title": title}
    }
    resp = sheets_service.spreadsheets().create(body=spreadsheet_body, fields="spreadsheetId,spreadsheetUrl").execute()
    return resp


def write_values_to_sheet(spreadsheet_id: str, values: Sequence[Sequence[Any]], creds: Credentials, range_name: str = "Sheet1!A1") -> Dict[str, Any]:
    sheets_service = build("sheets", "v4", credentials=creds)
    body = {"values": [list(r) for r in values]}
    resp = sheets_service.spreadsheets().values().update(
        spreadsheetId=spreadsheet_id,
        range=range_name,
        valueInputOption="RAW",
        body=body
    ).execute()
    return resp


def make_file_public_anyone_with_link(spreadsheet_id: str, creds: Credentials) -> Dict[str, Any]:
    """Use Drive API to set permission so anyone with link can view."""
    drive_service = build("drive", "v3", credentials=creds)
    permission = {"type": "anyone", "role": "reader"}
    resp = drive_service.permissions().create(fileId=spreadsheet_id, body=permission, fields="id").execute()
    return resp


def _encode_email_message(msg: EmailMessage) -> Dict[str, str]:
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    return {"raw": raw}


def send_gmail_text(to: str, subject: str, body_text: str, creds: Credentials, sender: str = "me") -> Dict[str, Any]:
    """Send an email using Gmail API with given credentials."""
    service = build("gmail", "v1", credentials=creds)
    msg = EmailMessage()
    msg["To"] = to
    if sender and sender != "me":
        msg["From"] = sender
    msg["Subject"] = subject
    msg.set_content(body_text)
    message_body = _encode_email_message(msg)
    resp = service.users().messages().send(userId="me", body=message_body).execute()
    return resp


if __name__ == "__main__":
    # Replace this with the recipient you want to send the link to:
    RECIPIENT = "ytscientist.krishna@gmail.com"

    # Title for the new sheet
    SHEET_TITLE = "f1 standings"

    # Data you provided (header + rows). Keep as list of lists.
    values: List[List[Any]] = [
        ["#", "Driver", "Nat", "Team", "Pts"],
        ["1", "", "GBR", "McLaren", "357"],
        ["2", "", "AUS", "McLaren", "356"],
        ["3", "", "NED", "Red Bull", "321"],
        ["4", "", "GBR", "Mercedes", "258"],
        ["5", "", "MON", "Ferrari", "210"],
        ["6", "", "GBR", "Ferrari", "146"],
        ["7", "", "ITA", "Mercedes", "97"],
        ["8", "", "THA", "Williams", "73"],
        ["9", "", "GER", "Sauber", "41"],
        ["10", "", "FRA", "Racing Bulls", "39"],
        ["11", "", "ESP", "Williams", "38"],
        ["12", "", "ESP", "Aston Martin", "37"],
        ["13", "", "GBR", "Haas", "32"],
        ["14", "", "CAN", "Aston Martin", "32"],
        ["15", "", "NZL", "Racing Bulls", "30"],
        ["16", "", "FRA", "Haas", "30"],
        ["17", "", "JPN", "Red Bull", "28"],
        ["18", "", "FRA", "Alpine", "20"],
        ["19", "", "BRA", "Sauber", "19"],
        ["20", "", "ARG", "Alpine", "0"],
        ["21", "", "AUS", "Alpine", "0"],
    ]

    try:
        creds = get_creds()  # will prompt for scopes on first run

        # 1) Create spreadsheet
        created = create_spreadsheet(SHEET_TITLE, creds)
        spreadsheet_id = created.get("spreadsheetId")
        spreadsheet_url = created.get("spreadsheetUrl")
        print(f"Spreadsheet created: ID={spreadsheet_id}, URL={spreadsheet_url}")

        # 2) Write values
        write_resp = write_values_to_sheet(spreadsheet_id, values, creds, range_name="Sheet1!A1")
        print("Wrote data to sheet:", write_resp.get("updatedCells"))

        # 3) Make the file shareable (anyone with link can view)
        perm_resp = make_file_public_anyone_with_link(spreadsheet_id, creds)
        print("Set file permission id:", perm_resp.get("id"))

        # 4) Send the link by email
        email_subject = f"{SHEET_TITLE} - link"
        email_body = f"Hi,\n\nI've created the sheet \"{SHEET_TITLE}\" and added the standings. You can view it here:\n\n{spreadsheet_url}\n\nRegards"
        send_resp = send_gmail_text(RECIPIENT, email_subject, email_body, creds)
        print("Email sent. Gmail response id:", send_resp.get("id"))

    except HttpError as e:
        print("Google API error:", e)
    except Exception as e:
        print("Error:", e)
