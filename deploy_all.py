import os
import subprocess
import yaml
from dotenv import load_dotenv
import traceback

# utils.py에서 send_telegram_message 함수를 가져옵니다.
from utils import send_telegram_message

# .env 파일에서 환경 변수 로드
load_dotenv()

def load_config():
    """config.yaml 파일을 로드합니다."""
    with open('config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def main():
    """
    전체 자동 포스팅 프로세스를 실행하고, 성공/실패 여부에 관계없이
    최종 결과를 텔레그램으로 보고합니다.
    """
    log_messages = []
    
    # 텔레그램 설정은 먼저 로드합니다.
    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    
    # config 로드
    config = load_config()
    BLOG_VERSION = config.get('blog_version', 'unknown')

    try:
        log_messages.append(f"🚀 *Deploy posts* V{BLOG_VERSION} 작업을 시작합니다.")
        
        # enhanced_auto_post.py 스크립트 실행
        # 이 스크립트는 자체적으로 로그를 출력하고, 성공/실패 시 상세 내용을 반환합니다.
        # 따라서 여기서는 실행 결과(stdout/stderr)를 캡처하여 로그에 추가합니다.
        
        process = subprocess.run(
            ['python', 'enhanced_auto_post.py'],
            capture_output=True,
            text=True,
            check=True, # 실패 시 CalledProcessError를 발생시킵니다.
            encoding='utf-8'
        )
        
        # enhanced_auto_post.py의 표준 출력을 로그에 추가
        log_messages.append("\n--- enhanced_auto_post.py 실행 로그 ---")
        log_messages.append(process.stdout)
        
        # 최종 성공 메시지 추가
        # enhanced_auto_post.py의 마지막 로그에서 성공 여부를 가져올 수 있습니다.
        if "🎉 *Deploy posts* ✅ 성공" in process.stdout or "[SUCCESS]" in process.stdout:
            # 제목 등 주요 정보를 파싱해서 추가할 수도 있습니다.
            # 여기서는 간단히 성공했다는 사실만 기록합니다.
            log_messages.insert(0, f"🎉 *Deploy posts* ✅ 성공\n*V{BLOG_VERSION}*")
        else:
            # 예상치 못한 성공 로그 형식일 경우
            log_messages.insert(0, f"🤔 *Deploy posts* 실행 완료 (성공 여부 불확실)\n*V{BLOG_VERSION}*")

    except subprocess.CalledProcessError as e:
        # 스크립트 실행 실패 시
        print(f"enhanced_auto_post.py 실행 중 에러 발생 (Exit Code: {e.returncode})")
        
        # 실패 메시지를 로그 맨 앞에 추가
        log_messages.insert(0, f"🚨 *Deploy posts* ❌ 실패\n*V{BLOG_VERSION}*")

        # 표준 출력과 표준 에러를 모두 로그에 포함
        log_messages.append("\n--- STDOUT ---")
        log_messages.append(e.stdout if e.stdout else " (내용 없음)")
        log_messages.append("\n--- STDERR ---")
        log_messages.append(e.stderr if e.stderr else " (내용 없음)")
        
    except Exception as e:
        # 그 외 예외 처리 (e.g., 파일 못찾음 등)
        print(f"예상치 못한 에러 발생: {e}")
        detailed_error = traceback.format_exc()
        
        log_messages.insert(0, f"🚨 *Deploy posts* ❌ 실패\n*V{BLOG_VERSION}*")
        log_messages.append(f"\n*FATAL ERROR:*\n`{detailed_error}`")

    finally:
        # --- 최종 알림 ---
        # 성공/실패와 관계없이 항상 실행되어 텔레그램으로 로그 전송
        if log_messages:
            final_report = "\n".join(log_messages)
            print("\n--- 최종 작업 보고서 ---\n" + final_report + "\n--------------------")
            send_telegram_message(telegram_bot_token, telegram_chat_id, final_report)
        else:
            # 어떠한 로그도 기록되지 않은 예외적인 경우
            fallback_message = "작업이 실행되었으나, 생성된 로그가 없습니다."
            print(fallback_message)
            send_telegram_message(telegram_bot_token, telegram_chat_id, fallback_message)


if __name__ == "__main__":
    main()
