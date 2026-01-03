import os
import yaml
import traceback
import requests  # requests를 import 합니다.
import subprocess
from datetime import datetime
from dotenv import load_dotenv

# .env 파일에서 환경 변수 로드
load_dotenv()

# --- send_telegram_message 함수를 여기에 직접 정의 ---
def send_telegram_message(bot_token, chat_id, message):
    """텔레그램으로 메시지를 보냅니다."""
    if not bot_token or not chat_id:
        print("Telegram Bot Token or Chat ID is not set. Skipping notification.")
        return
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    # 텔레그램 메시지 최대 길이(4096자)에 맞게 자르기
    max_len = 4096
    if len(message) > max_len:
        message = message[:max_len - 15] + "\n... (로그 잘림)"
        
    payload = {
        'chat_id': chat_id,
        'text': message,
        'parse_mode': 'HTML'  # HTML 파싱을 위해 parse_mode 추가
    }
    
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        print("Telegram message sent successfully.")
    except requests.exceptions.RequestException as e:
        print(f"Failed to send Telegram message: {e}")

# --- 메인 실행 함수 ---
def main():
    log_messages = []
    config = {}  # config 변수 초기화
    
    # 환경 변수부터 로드 (config 로드 실패 시에도 알림을 보내기 위함)
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    run_url = f"https://github.com/{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}"

    try:
        # --- 1. 설정 파일 로드 ---
        log_messages.append("✅ 1. 설정 로드")
        with open('config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        BLOG_VERSION = config.get('blog_version', '16.0')
        log_messages.append(f"   - 버전: V{BLOG_VERSION}")

        # --- 2. enhanced_auto_post.py 스크립트 실행 ---
        log_messages.append("\n✅ 2. 메인 포스팅 스크립트 실행...")
        
        # subprocess.run을 사용하여 자식 스크립트를 실행하고 실시간 출력을 캡처
        process = subprocess.Popen(
            ['python', 'enhanced_auto_post.py'],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8'
        )

        # 자식 스크립트의 출력을 실시간으로 읽어서 로그에 추가
        for line in iter(process.stdout.readline, ''):
            clean_line = line.strip()
            print(clean_line) # 터미널에도 실시간 출력
            log_messages.append(f"   > {clean_line}")
        
        process.stdout.close()
        return_code = process.wait()

        if return_code != 0:
            raise subprocess.CalledProcessError(return_code, process.args)

        # --- 3. 성공 메시지 구성 ---
        log_messages.insert(0, f"🎉 *Deploy posts* ✅ 성공\n*V{BLOG_VERSION}* | <a href='{run_url}'>Actions 로그</a>")

    except Exception as e:
        # 에러 발생 시 로그 기록
        print(f"An error occurred in deploy_all.py: {e}")
        detailed_error = traceback.format_exc()
        print(detailed_error)
        
        # 실패 메시지 구성
        blog_version_for_error = config.get('blog_version', 'unknown')
        log_messages.insert(0, f"🚨 *Deploy posts* ❌ 실패\n*V{blog_version_for_error}* | <a href='{run_url}'>Actions 로그</a>")
        log_messages.append(f"\n*ERROR DETAILS:*\n<pre>{detailed_error}</pre>")

    finally:
        # --- 4. 최종 알림 ---
        # 성공/실패 여부와 관계없이 무조건 실행
        if log_messages:
            final_report = "\n".join(log_messages)
            print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
            send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)

if __name__ == "__main__":
    main()
