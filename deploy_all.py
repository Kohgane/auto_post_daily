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
    """HTML 특수 문자를 이스케이프하여 텔레그램 파싱 오류를 방지합니다."""
    return html.escape(str(text))

def send_telegram_message(bot_token, chat_id, message):
    """단 한 번의 최종 알림을 보냅니다."""
    if not bot_token or not chat_id:
        print("텔레그램 설정이 없어 알림을 건너뜁니다.")
        return

    max_len = 4096
    if len(message) > max_len:
        message = message[:max_len - 20] + "\n...(로그 잘림)..."

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("최종 텔레그램 보고서 전송 성공.")
    except requests.exceptions.RequestException as e:
        print(f"텔레그램 보고서 전송 실패: {e.response.text if e.response else e}")

def main():
    """
    자식 스크립트의 성공/실패를 완벽하게 제어하고, 단 한 번의 최종 알림을 보냅니다.
    """
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    script_path = os.path.join(workspace, "enhanced_auto_post.py")

    exit_code = 0
    final_log_report = ""

    try:
        process = subprocess.run(
            ['python', script_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
        )

        exit_code = process.returncode
        
        # 표준 출력(stdout)과 표준 에러(stderr)를 모두 수집
        stdout_log = f"--- 실행 로그 (STDOUT) ---\n<pre>{escape_html(process.stdout)}</pre>" if process.stdout else ""
        stderr_log = f"--- 에러 로그 (STDERR) ---\n<pre>{escape_html(process.stderr)}</pre>" if process.stderr else ""
        
        # 성공/실패에 따른 헤더 설정
        if exit_code == 0:
            header = "🎉 <b>Deploy posts</b> ✅ 성공"
        else:
            header = f"🚨 <b>Deploy posts</b> ❌ 실패 (Exit Code: {exit_code})"
            
        # 버전 및 Actions 링크 정보
        try:
            with open(os.path.join(workspace, 'config.yaml'), 'r', encoding='utf-8') as f:
                version = yaml.safe_load(f).get('blog_version', 'N/A')
        except Exception:
            version = "N/A"
        
        run_id, repo = os.getenv('GITHUB_RUN_ID'), os.getenv('GITHUB_REPOSITORY')
        info_line = f"<i>V{version}</i> | <a href='https://github.com/{repo}/actions/runs/{run_id}'>Actions 로그</a>" if repo and run_id else f"<i>V{version}</i>"

        # 최종 보고서 조합
        final_log_report = f"{header}\n{info_line}\n\n{stdout_log}\n{stderr_log}"

    except Exception:
        # deploy_all.py 자체에서 예상치 못한 오류 발생 시
        exit_code = 1
        error_details = f"<b>치명적 오류 (deploy_all.py):</b>\n<pre>{escape_html(traceback.format_exc())}</pre>"
        final_log_report = f"🚨 <b>Deploy posts</b> ❌ 실패\n{error_details}"
    
    finally:
        # 어떤 경우에도 마지막에 딱 한 번만 실행
        print("\n--- 최종 작업 보고서 ---\n" + final_log_report + "\n--------------------")
        send_telegram_message(telegram_bot_token, telegram_chat_id, final_log_report)

    # 최종 exit 코드로 GitHub Actions의 성공/실패 결정
    if exit_code != 0:
        exit(exit_code)

if __name__ == "__main__":
    main()
