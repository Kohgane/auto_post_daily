# -*- coding: utf-8 -*-
"""
네이버 카페 게시 퍼블리셔

네이버 카페 글쓰기 기능을 제공합니다.
네이버 Open API를 통한 카페 글 게시를 지원하며,
API가 설정되지 않은 경우에는 조용히 스킵합니다.

환경 변수:
  NAVER_CAFE_ID         - 네이버 카페 ID (카페 URL의 clubid)
  NAVER_CLIENT_ID       - 네이버 Open API 클라이언트 ID
  NAVER_CLIENT_SECRET   - 네이버 Open API 클라이언트 시크릿
  NAVER_ACCESS_TOKEN    - 네이버 OAuth 2.0 액세스 토큰
  NAVER_CAFE_MENU_ID    - 게시할 카페 게시판(메뉴) ID (기본값: 0 → 기본 게시판)
"""
import logging
import os
from typing import Optional, Tuple

import requests

logger = logging.getLogger(__name__)

_NAVER_CAFE_WRITE_URL = "https://openapi.naver.com/v1/cafe/{club_id}/menu/{menu_id}/articles"


def _get_headers() -> Optional[dict]:
    """네이버 API 요청 헤더 생성.

    액세스 토큰(OAuth) 또는 클라이언트 자격증명 중 사용 가능한 것을 선택합니다.

    Returns:
        인증 헤더 dict, 또는 필수 값이 없으면 None.
    """
    access_token = os.getenv("NAVER_ACCESS_TOKEN", "").strip()
    if access_token:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=utf-8",
        }

    client_id = os.getenv("NAVER_CLIENT_ID", "").strip()
    client_secret = os.getenv("NAVER_CLIENT_SECRET", "").strip()
    if client_id and client_secret:
        return {
            "X-Naver-Client-Id": client_id,
            "X-Naver-Client-Secret": client_secret,
            "Content-Type": "application/json; charset=utf-8",
        }

    return None


def post_to_naver_cafe(
    title: str,
    content: str,
    cafe_id: str = "",
    menu_id: str = "",
) -> Tuple[bool, str, Optional[str]]:
    """네이버 카페에 글을 게시합니다.

    Args:
        title:    게시글 제목
        content:  게시글 본문 (HTML 또는 텍스트)
        cafe_id:  카페 ID (미입력 시 환경변수 NAVER_CAFE_ID 사용)
        menu_id:  게시판(메뉴) ID (미입력 시 환경변수 NAVER_CAFE_MENU_ID 또는 기본값 "0")

    Returns:
        (success: bool, message: str, post_url: Optional[str])

    Note:
        환경 변수가 설정되지 않은 경우에는 즉시 (False, "Not configured", None)를 반환하여
        상위 레벨에서 조용히 스킵할 수 있도록 합니다.
    """
    cafe_id = cafe_id or os.getenv("NAVER_CAFE_ID", "").strip()
    menu_id = menu_id or os.getenv("NAVER_CAFE_MENU_ID", "0").strip()

    if not cafe_id:
        logger.debug("NaverCafe: NAVER_CAFE_ID not set, skipping")
        return False, "Not configured", None

    headers = _get_headers()
    if not headers:
        logger.debug("NaverCafe: No auth credentials set, skipping")
        return False, "Not configured", None

    url = _NAVER_CAFE_WRITE_URL.format(club_id=cafe_id, menu_id=menu_id)

    payload = {
        "subject": title,
        "content": content,
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=30)

        logger.info(f"NaverCafe: HTTP {resp.status_code}")

        if resp.status_code in (200, 201):
            data = resp.json()
            post_url = (
                data.get("result", {}).get("articleUrl", "")
                or data.get("articleUrl", "")
                or ""
            )
            logger.info(
                f"NaverCafe: ✅ Posted successfully → {post_url or '(no URL)'}")
            return True, "Success", post_url or None

        error_text = resp.text[:300] if resp.text else "No error body"
        logger.warning(f"NaverCafe: ❌ HTTP {resp.status_code} — {error_text}")
        return False, f"HTTP {resp.status_code}", None

    except requests.exceptions.Timeout:
        logger.warning("NaverCafe: Request timed out")
        return False, "Timeout", None

    except Exception as exc:
        logger.warning(f"NaverCafe: Exception — {exc}")
        return False, str(exc)[:100], None
