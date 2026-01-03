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
    """HTML 특수 문자를 이스케이프합니다."""
    return html.escape(str(text))

def send_telegram_message(bot_token, chat_id, message):
    """텔레그램으로 메시지를 보냅니다."""
    if not bot_token or not chat_id:
        print("Telegram Bot Token/Chat ID가 없어 알림을 건너뜁니다.")
        return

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
        print(f"텔레그램 메시지 전송 실패: {e.response.text if e.response else e}")

def run_script(script_name, log_body):
    """스크립트를 실행하고 로그를 기록합니다."""
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    script_path = os.path.join(workspace, script_name)
    log_body.append(f"--- <b>{script_name}</b> 실행 ---")
    
    try:
        process = subprocess.run(
            ['python', script_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
            check=True  # 실패 시 CalledProcessError 발생
        )
        if process.stdout:
            log_body.append(f"<pre>{escape_html(process.stdout)}</pre>")
        if process.stderr:
            log_body.append(f"<b>[STDERR]</b>\n<pre>{escape_html(process.stderr)}</pre>")
        return True
    except FileNotFoundError:
        log_body.append(f"<b>치명적 오류:</b> 스크립트 파일을 찾을 수 없습니다: {script_path}")
        return False
    except subprocess.CalledProcessError as e:
        log_body.append(f"<b>스크립트 실행 실패 (Exit Code: {e.returncode})</b>")
        if e.stdout:
            log_body.append(f"<b>[STDOUT]</b>\n<pre>{escape_html(e.stdout)}</pre>")
        if e.stderr:
            log_body.append(f"<b>[STDERR]</b>\n<pre>{escape_html(e.stderr)}</pre>")
        return False
    except Exception:
        log_body.append(f"<b>알 수 없는 오류:</b>\n<pre>{escape_html(traceback.format_exc())}</pre>")
        return False

def main():
    """
    모든 스크립트를 순차적으로 실행하고, 최종 결과를 단 한번만 보고합니다.
    """
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    log_header = ""
    log_body = []
    
    # --- 스크립트 순차 실행 ---
    # 1. get_trends.py 실행 (trends.yaml 생성)
    success = run_script('get_trends.py', log_body)
    
    # 2. get_trends.py 성공 시에만 enhanced_auto_post.py 실행
    if success:
        success = run_script('enhanced_auto_post.py', log_body)

    # --- 최종 결과 판정 ---
    if success:
        log_header = "🎉 <b>Deploy posts</b> ✅ 성공"
    else:
        log_header = "🚨 <b>Deploy posts</b> ❌ 실패"

    # --- 최종 알림 전송 ---
    try:
        workspace = os.getenv("GITHUB_WORKSPACE", ".")
        with open(os.path.join(workspace, 'config.yaml'), 'r', encoding='utf-8') as f:
            version = yaml.safe_load(f).get('blog_version', 'N/A')
    except Exception:
        version = "N/A"
        
    run_id = os.getenv('GITHUB_RUN_ID')
    repo = os.getenv('GITHUB_REPOSITORY')
    info_line = f"<i>V{version}</i>"
    if repo and run_id:
        info_line += f" | <a href='https://github.com/{repo}/actions/runs/{run_id}'>Actions 로그</a>"

    final_report = f"{log_header}\n{info_line}\n\n" + "\n\n".join(log_body)
    
    print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
    send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)

    # 실패 시 GitHub Actions를 실패로 종료
    if not success:
        exit(1)

if __name__ == "__main__":
    main()
