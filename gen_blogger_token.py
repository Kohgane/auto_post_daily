# gen_blogger_token.py
"""
Blogger API용 token.json 재발급 스크립트
--------------------------------------
- 로컬 PC에서만 실행하세요 (GitHub Actions에서는 동작하지 않음).
- credentials.json (Google Cloud Console에서 받은 파일)이 필요합니다.
- 실행하면 브라우저가 열리고 Google 계정 로그인/동의를 거친 뒤 token.json이 생성됩니다.
- 생성된 token.json은 GitHub Secrets에 업로드하세요 (base64로 인코딩 후 GCP_TOKEN_JSON_B64에 저장).
"""

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import os

# Blogger API 권한 범위
SCOPES = ["https://www.googleapis.com/auth/blogger"]

def main():
    if not os.path.exists("credentials.json"):
        raise FileNotFoundError("credentials.json 파일이 현재 디렉토리에 없습니다!")

    flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
    creds = flow.run_local_server(port=0)  # 브라우저 창 자동 열림 → 로그인/동의
    
    # token.json 저장
    with open("token.json", "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    print("✅ token.json 파일이 생성되었습니다. (이 파일을 base64 인코딩해 GitHub Secrets에 올리세요)")

    # 연결 테스트 (선택 사항)
    service = build("blogger", "v3", credentials=creds)
    user = service.users().get(userId="self").execute()
    print(f"현재 계정: {user.get('displayName')} (ID: {user.get('id')})")

if __name__ == "__main__":
    main()
