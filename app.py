import os
import sqlite3
import uuid
import requests
from flask import Flask, request, redirect, render_template_string, make_response, g

app = Flask(__name__)

# --- Configuration ---
# Replace these with your actual Zid App credentials
CLIENT_ID = "CLIENT_ID"
CLIENT_SECRET = "CLIENT_SECRET"
REDIRECT_URI = "https://domain.example/callback" # Must match your Zid App setup (Callback URL)

DATABASE = 'zid_app.db' # SQLite DB

# --- Database Setup & Helpers ---
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        db.execute('''
            CREATE TABLE IF NOT EXISTS merchants (
                id INTEGER PRIMARY KEY,
                store_id TEXT NOT NULL,
                access_token TEXT,
                authorization TEXT,
                embedded_token TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        db.commit()

# --- Zid API Helpers ---
def fetch_merchant_profile(authorization, access_token):
    """
    Fetches the store profile to get the store_id.
    """
    headers = {
        'Authorization': f'Bearer {authorization}',
        'x-manager-token': access_token,
        'Accept': 'application/json'
    }
    response = requests.get("https://api.zid.sa/v1/managers/account/profile", headers=headers)
    
    if response.status_code == 200:
        data = response.json()
        store_info = data.get('user', {}).get('store', {})
        return {
            'store_id': str(store_info.get('id', 'unknown_id'))
        }
    return {'store_id': 'unknown_id'}

def register_embedded_token(authorization, access_token, embedded_uuid):
    """Registers the generated UUID with Zid."""
    headers = {
        'Authorization': f'Bearer {authorization}',
        'x-manager-token': access_token,
        'Content-Type': 'application/json'
    }
    payload = {"token": embedded_uuid}
    response = requests.post(
        "https://api.zid.sa/v1/managers/embedded-apps-token", 
        headers=headers, 
        json=payload
    )
    return response.status_code in [200, 201]

# --- Routes ---

# Redirection URL in ZID Partner Dashboard
@app.route('/install')
def install():
    """Step 1: Redirect merchant to Zid for installation."""
    auth_url = (
        f"https://oauth.zid.sa/oauth/authorize?"
        f"client_id={CLIENT_ID}&"
        f"redirect_uri={REDIRECT_URI}&"
        f"response_type=code&"
        f"scope=embedded_apps_tokens_write"
    )
    return redirect(auth_url)


# Callback URL in ZID Partner Dashboard
@app.route('/callback')
def callback():
    """Step 2 & 3: Handle OAuth callback, get tokens, and register UUID."""
    code = request.args.get('code')
    if not code:
        return "Authorization code missing.", 400

    # Step 2: Exchange code for tokens
    token_payload = {
        'grant_type': 'authorization_code',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'redirect_uri': REDIRECT_URI,
        'code': code
    }
    
    token_resp = requests.post("https://oauth.zid.sa/oauth/token", data=token_payload)
    if token_resp.status_code != 200:
        return f"Failed to fetch tokens: {token_resp.text}", 400
        
    token_data = token_resp.json()
    access_token = token_data.get('access_token')
    authorization = token_data.get('authorization')
    
    # Fetch merchant details to get store_id
    store_info = fetch_merchant_profile(authorization, access_token)
    
    # Step 3: Generate a UUID and register it with Zid
    embedded_uuid = str(uuid.uuid4())
    registration_success = register_embedded_token(authorization, access_token, embedded_uuid)
    
    if not registration_success:
        return "Failed to register embedded token with Zid.", 500

    # Save everything to the database
    db = get_db()
    
    # Delete older installations for this specific store to keep DB clean
    db.execute("DELETE FROM merchants WHERE store_id = ?", (store_info['store_id'],))
    
    db.execute('''
        INSERT INTO merchants (store_id, access_token, authorization, embedded_token)
        VALUES (?, ?, ?, ?)
    ''', (store_info['store_id'], access_token, authorization, embedded_uuid))
    db.commit()

    return "App successfully installed! You can now close this tab and open the app in your Zid Merchant Dashboard."


# Application URL in ZID Partner Dashboard
@app.route('/embedded/application')
def embedded_app():
    """Step 4, 5 & 6: Serve the embedded iframe application at a fixed URL."""
    token = request.args.get('token')
    language = request.args.get('language', 'en')
    
    if not token:
        return "Missing token parameter.", 400
        
    # Look up the merchant by the embedded_token (UUID)
    db = get_db()
    cursor = db.execute("SELECT * FROM merchants WHERE embedded_token = ?", (token,))
    merchant = cursor.fetchone()
    
    if not merchant:
        return "Merchant not found or token expired. Please re-install the application.", 404
        
    # Render the simple HTML interface
    html_content = '''
    <!DOCTYPE html>
    <html lang="{{ language }}">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Store Details</title>
        <style>
            body { 
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; 
                display: flex; 
                justify-content: center; 
                align-items: center; 
                height: 100vh; 
                margin: 0;
                background-color: #f4f6f8; 
            }
            .card { 
                background: #ffffff; 
                padding: 3rem; 
                border-radius: 12px; 
                box-shadow: 0 4px 12px rgba(0,0,0,0.05); 
                text-align: center;
                border: 1px solid #e1e3e5;
            }
            .store-id-label {
                color: #202223;
                font-size: 1.2rem;
                margin-bottom: 0.5rem;
                display: block;
            }
            .store-id { 
                color: #2c6ecb; 
                font-size: 2rem; 
                font-weight: bold;
                background: #f4f6f8;
                padding: 1rem 2rem;
                border-radius: 8px;
                display: inline-block;
            }
        </style>
    </head>
    <body>
        <div class="card">
            <span class="store-id-label">Connected Store ID</span>
            <div class="store-id">{{ merchant['store_id'] }}</div>
        </div>
    </body>
    </html>
    '''
    
    response = make_response(render_template_string(
        html_content, 
        merchant=merchant, 
        language=language
    ))
    
    # --- Content Security Policy (CRITICAL for Zid Iframe) ---
    csp_header = (
        "style-src 'self' 'unsafe-inline' *; "
        "font-src 'self' 'unsafe-inline' data: *; "
        "default-src 'self' *.zid.dev web.zid.sa dashboard.zid.sa; "
        "script-src 'self' 'unsafe-inline' *; "
        "frame-ancestors 'self' *.zid.dev web.zid.sa dashboard.zid.sa; "
        "connect-src 'self' 'unsafe-inline' *"
    )
    response.headers['Content-Security-Policy'] = csp_header
    
    return response

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)