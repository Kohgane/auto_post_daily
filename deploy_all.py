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
        # HTML 파싱 오류 시, 일반 텍스트로 다시 시도
        if e.response and e.response.status_code == 400:
            print("HTML 파싱 오류 가능성. 일반 텍스트로 재시도합니다.")
            # 실패한 메시지의 HTML을 제거하고 다시 보냄
            safe_text = BeautifulSoup(message, "html.parser").get_text()
            payload['text'] = "<b>[HTML 파싱 오류 발생]</b>\n아래는 일반 텍스트 로그입니다.\n\n" + safe_text
            payload.pop('parse_mode', None)
            try:
                fallback_response = requests.post(url, json=payload)
                fallback_response.raise_for_status()
                print("일반 텍스트로 텔레그램 메시지 전송 성공.")
            except requests.exceptions.RequestException as fallback_e:
                print(f"일반 텍스트 재시도 실패: {fallback_e}")

def main():
    """
    메인 스크립트를 실행하고, 성공/실패 결과를 정확히 판단하여 텔레그램으로 *단 한번만* 보고합니다.
    """
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    workspace = os.getenv("GITHUB_WORKSPACE", ".")
    script_path = os.path.join(workspace, "enhanced_auto_post.py")

    log_header = ""
    log_body = []
    
    try:
        # 스크립트 실행
        process = subprocess.run(
            ['python', script_path],
            capture_output=True,
            text=True,
            encoding='utf-8',
        )

        # 자식 프로세스의 출력을 로그에 추가 (이스케이프 처리)
        if process.stdout:
            log_body.append("--- 실행 로그 (STDOUT) ---")
            log_body.append(f"<pre>{escape_html(process.stdout)}</pre>")
        
        if process.stderr:
            log_body.append("--- 에러 로그 (STDERR) ---")
            log_body.append(f"<pre>{escape_html(process.stderr)}</pre>")
        
        # 리턴 코드로 성공/실패 판단
        if process.returncode == 0:
            log_header = "🎉 <b>Deploy posts</b> ✅ 성공"
        else:
            log_header = f"🚨 <b>Deploy posts</b> ❌ 실패 (Exit Code: {process.returncode})"

    except Exception as e:
        log_header = "🚨 <b>Deploy posts</b> ❌ 실패 (deploy_all.py 자체 오류)"
        log_body.append("<b>치명적 오류:</b>")
        log_body.append(f"<pre>{escape_html(traceback.format_exc())}</pre>")
        # 이 경우, 프로세스가 없으므로 바로 exit(1)을 호출하여 Actions 실패 처리
        exit_code = 1
    else:
        # 프로세스가 정상적으로 끝난 경우, 리턴 코드를 exit 코드로 사용
        exit_code = process.returncode

    finally:
        # --- 최종 알림 ---
        try:
            with open(os.path.join(workspace, 'config.yaml'), 'r', encoding='utf-8') as f:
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

    # 스크립트의 최종 exit 코드를 결정
    if exit_code != 0:
        exit(exit_code)

if __name__ == "__main__":
    main()
