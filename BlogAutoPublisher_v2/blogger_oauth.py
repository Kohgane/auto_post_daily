"""
한 번만 실행해서 token.json 생성.
1) Google Cloud Console에서 새 프로젝트 생성
2) Blogger API 사용 설정
3) OAuth 동의화면(외부/테스트) 구성
4) OAuth 클라이언트ID (데스크톱 앱) 생성 → 다운로드 파일을 루트에 credentials.json 이름으로 저장
5) 실행:  python blogger_oauth.py   → 브라우저 로그인 후 token.json 생성
"""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/blogger']

def run_flow():
    flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
    creds = flow.run_local_server(port=0)
    with open('token.json', 'w') as f:
        f.write(creds.to_json())
    print('Saved token.json')

if __name__ == '__main__':
    run_flow()
