import os
import json
import sys
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

# --- Configuration ---
KC_URL = "http://keycloak.shasha.tech"
KC_REALM = "gitlab-realm"
KC_CLIENT_ID = "gitlab"
KC_CLIENT_SECRET = os.environ.get('KC_CLIENT_SECRET')

GL_URL = "http://gitlab.shasha.tech" 
GL_TOKEN = os.environ.get('GL_TOKEN')

# --- The Sync Matrix ---
GROUP_MAPPINGS = {
    "platform": 40,
    "sec-ops":  30,
    "frontend": 30,
    "sysops":   30,
    "backend":  30
}

def make_request(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    
    req_data = None
    if data:
        if headers.get("Content-Type") == "application/json":
            req_data = json.dumps(data).encode("utf-8")
        else:
            from urllib.parse import urlencode
            req_data = urlencode(data).encode("utf-8")

    req = Request(url, data=req_data, headers=headers, method=method)
    
    try:
        with urlopen(req) as response:
            res_body = response.read().decode("utf-8")
            try:
                return response.status, json.loads(res_body)
            except json.JSONDecodeError:
                return response.status, res_body
    except HTTPError as e:
        err_body = e.read().decode("utf-8")
        try:
            return e.code, json.loads(err_body)
        except json.JSONDecodeError:
            return e.code, err_body
    except URLError as e:
        print(f"NETWORK ERROR: Cannot reach {url}. Reason: {e.reason}")
        return None, None

def main():
    print("Starting Keycloak to GitLab Group Sync (Multi-Group Matrix in Python)...")

    if not KC_CLIENT_SECRET or not GL_TOKEN:
        print("FAILED: Missing required environment variables KC_CLIENT_SECRET or GL_TOKEN.")
        sys.exit(1)

    # --- Authenticate with Keycloak ---
    token_url = f"{KC_URL}/realms/{KC_REALM}/protocol/openid-connect/token"
    token_payload = {
        "client_id": KC_CLIENT_ID,
        "client_secret": KC_CLIENT_SECRET,
        "grant_type": "client_credentials"
    }
    
    code, token_res = make_request(token_url, method="POST", data=token_payload)
    
    if code != 200:
        print(f"FAILED: Could not authenticate with Keycloak. Code {code}: {token_res}")
        sys.exit(1)

    kc_token = token_res.get("access_token")
    kc_headers = { "Authorization": f"Bearer {kc_token}" }
    gl_headers = { "PRIVATE-TOKEN": GL_TOKEN, "Content-Type": "application/json" }

    # --- Sync Process ---
    for target_group, access_level in GROUP_MAPPINGS.items():
        print(f"\n--- Processing Group: {target_group} (Target Level: {access_level}) ---")

        group_search_url = f"{KC_URL}/admin/realms/{KC_REALM}/groups?search={target_group}"
        code, groups = make_request(group_search_url, headers=kc_headers)
        
        if not isinstance(groups, list):
            print(f"ERROR: Keycloak returned unexpected data for group search: {groups}")
            continue

        kc_group = next((g for g in groups if g.get("name") == target_group), None)

        if not kc_group:
            print(f"WARN: Group '{target_group}' not found in Keycloak. Skipping.")
            continue

        members_url = f"{KC_URL}/admin/realms/{KC_REALM}/groups/{kc_group['id']}/members"
        code, members = make_request(members_url, headers=kc_headers)
        
        if not isinstance(members, list):
            print(f"ERROR: Keycloak returned unexpected data for members: {members}")
            continue

        print(f"Found {len(members)} users in Keycloak '{target_group}' group.")

        for user in members:
            username = user.get("username")
            
            gl_user_url = f"{GL_URL}/api/v4/users?username={username}"
            code, gl_users = make_request(gl_user_url, headers=gl_headers)
            
            if not isinstance(gl_users, list):
                print(f"API ERROR: GitLab returned an unexpected response for user '{username}': {gl_users}")
                continue

            if not gl_users:
                print(f"WARN: User '{username}' exists in Keycloak but hasn't logged into GitLab yet.")
                continue

            gl_user_id = gl_users[0].get("id")

            add_member_url = f"{GL_URL}/api/v4/groups/{target_group}/members"
            member_payload = { "user_id": gl_user_id, "access_level": access_level }
            
            res_code, res_body = make_request(add_member_url, method="POST", data=member_payload, headers=gl_headers)

            if res_code == 201:
                print(f"SUCCESS: Added {username} to GitLab group '{target_group}'")
            elif res_code in [400, 409]:
                print(f"SKIP: User {username} is already a member of '{target_group}'")
            else:
                print(f"FAILED to add {username} to {target_group}: Code {res_code} - {res_body}")

    print("\nMatrix Sync Complete.")

if __name__ == "__main__":
    main()