import os
import subprocess
import yaml
from dotenv import load_dotenv
import traceback
import requests
import html

# .env 파일에서 환경 변수 로드
load_dotenv()

def escape_html(text):
    """텔레그램 메시지 파싱 오류를 막기 위해 HTML 특수 문자를 이스케이프합니다."""
    if not isinstance(text, str):
        text = str(text)
    return html.escape(text)

def send_telegram_message(bot_token, chat_id, message):
    """텔레그램으로 메시지를 보냅니다. 메시지 길이 및 HTML 문법 오류를 처리합니다."""
    if not bot_token or not chat_id:
        print("Telegram Bot Token or Chat ID가 없어 알림을 건너뜁니다.")
        return

    # 메시지 최대 길이에 맞게 자르기
    max_len = 4096
    if len(message) > max_len:
        message = message[:max_len - 20] + "\n...(메시지 잘림)..."

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("텔레그램 메시지 전송 성공.")
    except requests.exceptions.RequestException as e:
        print(f"텔레그램 메시지 전송 실패: {e}")
        # HTML 파싱 오류 시, 일반 텍스트로 다시 시도
        if e.response and e.response.status_code == 400:
            print("HTML 파싱 오류 가능성. 일반 텍스트로 재시도합니다.")
            payload['text'] = "<b>[HTML 파싱 오류 발생]</b>\n아래는 일반 텍스트 로그입니다.\n\n" + payload['text']
            payload.pop('parse_mode', None)
            try:
                fallback_response = requests.post(url, json=payload)
                fallback_response.raise_for_status()
                print("일반 텍스트로 텔레그램 메시지 전송 성공.")
            except requests.exceptions.RequestException as fallback_e:
                print(f"일반 텍스트 재시도 실패: {fallback_e}")

def main():
    """
    메인 스크립트를 실행하고, 성공/실패 결과를 정확히 판단하여 텔레그램으로 보고합니다.
    """
    # 필수 환경 변수 먼저 로드
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    # 작업 공간 경로 설정 (GitHub Actions 환경 대응)
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    script_path = os.path.join(workspace, "enhanced_auto_post.py")

    log_header = ""
    log_body = []
    is_successful = False

    try:
        # 스크립트 실행
        process = subprocess.run(
            ['python', script_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
            # check=True를 사용하지 않고, 리턴 코드를 직접 확인합니다.
        )

        # 자식 프로세스의 출력을 로그에 추가
        if process.stdout:
            log_body.append("--- 실행 로그 ---")
            log_body.append(escape_html(process.stdout))
        
        if process.stderr:
            log_body.append("--- 에러 로그 (STDERR) ---")
            log_body.append(escape_html(process.stderr))
        
        # 리턴 코드로 성공/실패 판단
        if process.returncode == 0:
            log_header = "🎉 <b>Deploy posts</b> ✅ 성공"
            is_successful = True
        else:
            log_header = f"🚨 <b>Deploy posts</b> ❌ 실패 (Exit Code: {process.returncode})"
            is_successful = False

    except FileNotFoundError:
        log_header = "🚨 <b>Deploy posts</b> ❌ 실패"
        log_body.append(f"<b>치명적 오류:</b> 스크립트 파일을 찾을 수 없습니다: {script_path}")
        is_successful = False
        
    except Exception as e:
        log_header = "🚨 <b>Deploy posts</b> ❌ 실패"
        log_body.append("<b>치명적 오류 (deploy_all.py):</b>")
        # traceback을 안전하게 이스케이프
        log_body.append(f"<pre>{escape_html(traceback.format_exc())}</pre>")
        is_successful = False

    finally:
        # --- 최종 알림 ---
        # GitHub Actions 정보 추가
        try:
            with open('config.yaml', 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                version = config.get('blog_version', 'N/A')
        except Exception:
            version = "N/A"
            
        run_id = os.getenv('GITHUB_RUN_ID')
        repo = os.getenv('GITHUB_REPOSITORY')
        
        info_line = f"<i>V{version}</i>"
        if repo and run_id:
            info_line += f" | <a href='https://github.com/{repo}/actions/runs/{run_id}'>Actions 로그</a>"

        # 최종 보고서 조합
        final_report = f"{log_header}\n{info_line}\n\n" + "\n".join(log_body)
        
        print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
        send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)

if __name__ == "__main__":
    main()
