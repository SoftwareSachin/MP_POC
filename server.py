import os
import sys
import io
import re
import json
import requests
import urllib.parse
import traceback
from datetime import datetime
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from azure.storage.blob import BlobServiceClient
from openai import AzureOpenAI

# --- SYSTEM CONFIGURATION ---
# Force UTF-8 encoding for Windows Consoles
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 1. Load Environment Variables
load_dotenv()

# 2. Initialize MCP Server
mcp = FastMCP("Amplifi-Labour-Assistant")

# --- HELPER: GET MICROSOFT GRAPH TOKEN ---
def get_ms_graph_token():
    """
    Obtains a Bearer token for Microsoft Graph using Client Credentials Flow.
    """
    try:
        url = f"https://login.microsoftonline.com/{os.getenv('MS_TENANT_ID')}/oauth2/v2.0/token"
        payload = {
            'client_id': os.getenv('MS_CLIENT_ID'),
            'client_secret': os.getenv('MS_CLIENT_SECRET'),
            'scope': 'https://graph.microsoft.com/.default',
            'grant_type': 'client_credentials'
        }
        response = requests.post(url, data=payload)
        response.raise_for_status()
        return response.json().get("access_token")
    except Exception as e:
        print(f"[AUTH ERROR] Failed to obtain Graph Token: {e}")
        raise RuntimeError("Authentication with Microsoft failed. Check Client Secret.")

# --- HELPER: CLEAN WEBVTT TRANSCRIPT ---
def clean_vtt_transcript(vtt_content: str) -> str:
    """
    Parses raw WebVTT content from Teams and converts it into a clean, readable string.
    """
    lines = vtt_content.splitlines()
    cleaned_lines = []
    
    # Regex to capture speaker and text: <v Name>Text</v>
    pattern = re.compile(r"<v\s+(.*?)>(.*?)</v>")
    
    for line in lines:
        # Ignore metadata lines
        if "-->" in line or line.strip() == "WEBVTT" or not line.strip():
            continue
            
        match = pattern.search(line)
        if match:
            speaker = match.group(1)
            text = match.group(2)
            cleaned_lines.append(f"{speaker}: {text}")
        else:
            # Fallback for lines without tags
            cleaned_lines.append(line.strip())
            
    return "\n".join(cleaned_lines)

# --- TOOL 1: FETCH CASE DETAILS (LCMS Integration) ---
@mcp.tool()
def get_case_details(case_id: str) -> str:
    """
    Fetches labour case details from LCMS based on Case ID.
    Use this first to understand the context of the case.
    """
    mock_db = {
        "12345": {
            "applicant": "Ravi Kumar",
            "employer": "XYZ Constructions",
            "subject": "Non-Payment of Gratuity",
            "service_years": 6,
            "status": "Hearing Scheduled"
        },
        "99999": {
            "applicant": "Amit Singh",
            "employer": "Tech Solutions",
            "subject": "Bonus Issue",
            "service_years": 3,
            "status": "New Application"
        }
    }
    case = mock_db.get(case_id)
    if case:
        return json.dumps(case, indent=2)
    return "Case ID not found in LCMS database."

# --- TOOL 2: SECURITY CHECK (Validation) ---
@mcp.tool()
def validate_eligibility(service_years: int, act_type: str = "Gratuity") -> str:
    """
    Validates if the applicant is eligible under the Labour Act.
    For Gratuity, minimum 5 years service is required.
    """
    if act_type == "Gratuity":
        if service_years >= 5:
            return "✅ ELIGIBLE: Applicant has completed 5+ years of service."
        else:
            return "❌ INELIGIBLE: Service is less than 5 years."
    return "✅ ELIGIBLE: General eligibility passed."

# --- TOOL 3: FETCH & SUMMARIZE HEARING ---
@mcp.tool()
def process_hearing_transcript(meeting_url: str) -> str:
    """
    Fetches the transcript from Microsoft Teams using the meeting URL,
    cleans it, and generates a summary using Azure OpenAI.
    """
    try:
        # 1. URL se Organizer ID (Oid) nikalo
        decoded_url = urllib.parse.unquote(meeting_url)
        
        # Regex to find Oid
        oid_match = re.search(r'"Oid":"([a-f0-9\-]+)"', decoded_url, re.IGNORECASE)
        
        if not oid_match:
            return "Error: Could not find Organizer ID (Oid) in the meeting URL."
            
        user_id = oid_match.group(1)
        print(f"🔍 Found User ID: {user_id}")

        # 2. Token lo
        token = get_ms_graph_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        # 3. Meeting ID Dhundho
        print(f"🔍 Searching meeting in user {user_id}'s account...")
        
        filter_url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings?$filter=JoinWebUrl eq '{meeting_url}'"
        
        resp = requests.get(filter_url, headers=headers)
        
        if resp.status_code != 200:
            return f"Error Finding Meeting: {resp.status_code} - {resp.text}"
            
        data = resp.json()
        if not data.get('value'):
            return "Error: Meeting not found. Ensure URL is correct and Policy is applied via PowerShell."
            
        meeting_id = data['value'][0]['id']
        print(f"✅ Meeting ID Found: {meeting_id[:20]}...")

        # 4. Transcript List Lao
        trans_url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings/{meeting_id}/transcripts"
        t_resp = requests.get(trans_url, headers=headers)
        
        if t_resp.status_code != 200:
             return f"Error Listing Transcripts: {t_resp.status_code} - {t_resp.text}"
             
        t_data = t_resp.json()
        if not t_data.get('value'):
            return "Error: No transcripts found. Was transcription enabled?"
            
        transcript_id = t_data['value'][0]['id']
        
        # 5. Content Download Karo
        content_url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content"
        headers['Accept'] = "text/vtt"
        
        c_resp = requests.get(content_url, headers=headers)
        if c_resp.status_code != 200:
            return f"Error Downloading Content: {c_resp.status_code} - {c_resp.text}"
            
        # --- HERE IS THE FIX: CLEAN THE TRANSCRIPT ---
        raw_vtt = c_resp.text
        clean_text = clean_vtt_transcript(raw_vtt)
        print(f"✅ Transcript Downloaded & Cleaned ({len(clean_text)} chars).")

        # 6. Azure OpenAI Summary
        client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_KEY"),
            api_version=os.getenv("AZURE_OPENAI_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
        )
        
        response = client.chat.completions.create(
            model=os.getenv("AZURE_OPENAI_DEPLOYMENT"),
            messages=[
                {"role": "system", "content": "You are a legal assistant. Extract Key Discussion, Decisions, and Action Items."},
                {"role": "user", "content": clean_text}
            ]
        )
        
        summary = response.choices[0].message.content
        return f"TRANSCRIPT PROCESSED SUCCESSFULLY:\n\n{summary}"

    except Exception as e:
        traceback.print_exc()
        return f"System Error: {str(e)}"

# --- TOOL 4: UPLOAD FINAL RECORD (Azure Blob) ---
@mcp.tool()
def upload_final_record(case_id: str, summary_text: str) -> str:
    """
    Creates a final 'Order Sheet' combining the AI summary and notes,
    then uploads it to Azure Blob Storage.
    """
    try:
        file_name = f"Final_Order_Sheet_{case_id}.txt"
        
        # Create Content
        content = f"""
=========================================
      MP LABOUR DEPT - ORDER SHEET
=========================================
Case ID: {case_id}
Date: {datetime.now().isoformat()}

--- AI SUMMARY ---
{summary_text}

--- ATTACHMENTS ---
[Handwritten Note-Sheet Scanned Copy Attached via Mobile App]
=========================================
        """
        
        # Upload to Azure Blob
        print(f"[INFO] Uploading {file_name}...")
        blob_service_client = BlobServiceClient.from_connection_string(os.getenv("AZURE_STORAGE_CONN_STRING"))
        blob_client = blob_service_client.get_blob_client(container=os.getenv("AZURE_CONTAINER_NAME"), blob=file_name)
        
        blob_client.upload_blob(content, overwrite=True)
        
        return f"✅ Success! File uploaded to Azure: {file_name}"

    except Exception as e:
        return f"Upload Failed: {str(e)}"

if __name__ == "__main__":
    mcp.run()