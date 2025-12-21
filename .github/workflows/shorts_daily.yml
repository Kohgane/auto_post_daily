name: Shorts Daily

on:
  workflow_dispatch:
  schedule:
    - cron: "30 22 * * *"  # 매일 UTC 22:30 = KST 07:30

jobs:
  run-shorts:
    runs-on: ubuntu-latest
    outputs:
      video_url: ${{ steps.build_url.outputs.video_url }}
      video_id: ${{ steps.capture_id.outputs.video_id }}
      privacy_status: ${{ steps.validate_api.outputs.privacy_status }}
      upload_status: ${{ steps.validate_api.outputs.upload_status }}
      processing_status: ${{ steps.validate_api.outputs.processing_status }}
      http_status: ${{ steps.validate_http.outputs.http_status }}
      http_attempts: ${{ steps.validate_http.outputs.http_attempts }}
    steps:
      - name: Checkout
        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683  # v4.2.2 pinned

      - name: Show Python version (runner default)
        run: |
          python3 --version
          which python3

      - name: Install system deps (ffmpeg + fonts for KR/emoji)
        run: |
          sudo apt-get update
          sudo apt-get install -y ffmpeg fonts-noto-cjk fonts-noto-color-emoji

      - name: Install Python deps
        run: |
          python3 -m pip install --upgrade pip
          python3 -m pip install -r requirements.txt

      - name: Generate content-rich video (out/video.mp4)
        env:
          FONT_CJK: "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
          FONT_EMOJI: "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
        run: |
          set -euxo pipefail
          python3 -m shorts.generate_video

      - name: Preflight YouTube secrets
        env:
          YOUTUBE_CLIENT_ID: ${{ secrets.YOUTUBE_CLIENT_ID }}
          YOUTUBE_CLIENT_SECRET: ${{ secrets.YOUTUBE_CLIENT_SECRET }}
          YOUTUBE_REFRESH_TOKEN: ${{ secrets.YOUTUBE_REFRESH_TOKEN }}
        run: |
          set -e
          missing=0
          for k in YOUTUBE_CLIENT_ID YOUTUBE_CLIENT_SECRET YOUTUBE_REFRESH_TOKEN; do
            v=$(printenv "$k")
            if [ -z "$v" ]; then echo "[PRECHECK] missing: $k"; missing=1; else echo "[PRECHECK] $k present (length: ${#v})"; fi
          done
          if [ "$missing" = "1" ]; then echo "[PRECHECK] required YouTube secrets missing. Failing early."; exit 1; fi

      - name: Preflight token refresh (HTTP-only, no secrets logged)
        env:
          YOUTUBE_CLIENT_ID: ${{ secrets.YOUTUBE_CLIENT_ID }}
          YOUTUBE_CLIENT_SECRET: ${{ secrets.YOUTUBE_CLIENT_SECRET }}
          YOUTUBE_REFRESH_TOKEN: ${{ secrets.YOUTUBE_REFRESH_TOKEN }}
        run: |
          set -e
          STATUS=$(curl -s -o /dev/null -w "%{http_code}" -X POST "https://oauth2.googleapis.com/token" \
            -H "Content-Type: application/x-www-form-urlencoded" \
            --data-urlencode "client_id=${YOUTUBE_CLIENT_ID}" \
            --data-urlencode "client_secret=${YOUTUBE_CLIENT_SECRET}" \
            --data-urlencode "refresh_token=${YOUTUBE_REFRESH_TOKEN}" \
            --data-urlencode "grant_type=refresh_token" || true)
          echo "[PRECHECK] token endpoint HTTP status: ${STATUS}"
          if [ "${STATUS}" != "200" ]; then echo "[PRECHECK] invalid refresh-token/client pair"; exit 1; fi

      - name: Run Shorts generator (upload -> save video_id)
        env:
          YOUTUBE_CLIENT_ID: ${{ secrets.YOUTUBE_CLIENT_ID }}
          YOUTUBE_CLIENT_SECRET: ${{ secrets.YOUTUBE_CLIENT_SECRET }}
          YOUTUBE_REFRESH_TOKEN: ${{ secrets.YOUTUBE_REFRESH_TOKEN }}
          YOUTUBE_PRIVACY: "unlisted"
          PYTHONPATH: ${{ github.workspace }}
        run: |
          set -euxo pipefail
          python3 -m shorts.run_daily

      - name: Debug workspace
        run: |
          set -e
          echo "::group::workspace ls -R"; ls -R; echo "::endgroup::"
          echo "::group::artifacts"; if [ -d artifacts ]; then ls -l artifacts; else echo "no artifacts"; fi; echo "::endgroup::"

      - name: Capture video_id (fail if missing)
        id: capture_id
        run: |
          if [ -f artifacts/video_id.txt ]; then
            VID="$(cat artifacts/video_id.txt | tr -d '[:space:]')"
            echo "video_id=${VID}" >> "$GITHUB_OUTPUT"
            echo "[CAPTURE] video_id: ${VID}"
          else
            echo "[CAPTURE] artifacts/video_id.txt missing; failing job."
            exit 1
          fi

      - name: Build canonical watch URL
        id: build_url
        env:
          VID: ${{ steps.capture_id.outputs.video_id }}
        run: |
          set -e
          URL="https://www.youtube.com/watch?v=${VID}"
          mkdir -p artifacts
          echo "${URL}" > artifacts/video_url.txt
          echo "video_url=${URL}" >> "$GITHUB_OUTPUT"
          echo "[BUILD_URL] ${URL}"

      - name: Validate with YouTube API (processing + privacy)
        id: validate_api
        env:
          YOUTUBE_CLIENT_ID: ${{ secrets.YOUTUBE_CLIENT_ID }}
          YOUTUBE_CLIENT_SECRET: ${{ secrets.YOUTUBE_CLIENT_SECRET }}
          YOUTUBE_REFRESH_TOKEN: ${{ secrets.YOUTUBE_REFRESH_TOKEN }}
          VIDEO_ID: ${{ steps.capture_id.outputs.video_id }}
          PYTHONPATH: ${{ github.workspace }}
        run: |
          set -e
          python3 -m shorts.validate_youtube

      - name: Validate URL reachability (retry while processing)
        id: validate_http
        env:
          URL: ${{ steps.build_url.outputs.video_url }}
        run: |
          set -e
          echo "[VALIDATE] target URL: ${URL}"
          ATTEMPTS=10; SLEEP_SEC=30; OK=0; LAST=0
          for i in $(seq 1 ${ATTEMPTS}); do
            STATUS=$(curl -s -o /dev/null -w "%{http_code}" -L "${URL}" || true)
            LAST=${STATUS}; echo "[VALIDATE] attempt ${i}/${ATTEMPTS} -> HTTP ${STATUS}"
            if [ "${STATUS}" = "200" ]; then OK=1; break; fi
            sleep ${SLEEP_SEC}
          done
          echo "http_status=${LAST}" >> "$GITHUB_OUTPUT"
          echo "http_attempts=${ATTEMPTS}" >> "$GITHUB_OUTPUT"
          if [ "${OK}" != "1" ]; then echo "[VALIDATE] URL not accessible after retries. Failing."; exit 1; fi
          echo "[VALIDATE] URL OK"

  notify:
    runs-on: ubuntu-latest
    needs: [run-shorts]
    if: always()
    steps:
      - name: Telegram notify (always)
        env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          JOB_RESULT: ${{ needs.run-shorts.result }}
          REPO: ${{ github.repository }}
          RUN_ID: ${{ github.run_id }}
          VIDEO_URL: ${{ needs.run-shorts.outputs.video_url }}
          VIDEO_ID: ${{ needs.run-shorts.outputs.video_id }}
          PRIVACY: ${{ needs.run-shorts.outputs.privacy_status }}
          UPLOAD: ${{ needs.run-shorts.outputs.upload_status }}
          PROCESS: ${{ needs.run-shorts.outputs.processing_status }}
          HTTP_STATUS: ${{ needs.run-shorts.outputs.http_status }}
          HTTP_ATTEMPTS: ${{ needs.run-shorts.outputs.http_attempts }}
        run: |
          VURL="${VIDEO_URL:-없음}"; VID="${VIDEO_ID:-없음}"
          MSG="[*SHORTS*] 상태: ${JOB_RESULT}\nrepo: ${REPO}\nrun: https://github.com/${REPO}/actions/runs/${RUN_ID}\nvideo_id: ${VID}\nvideo_url: ${VURL}\nprivacy: ${PRIVACY:-알수없음}\nupload: ${UPLOAD:-알수없음}\nprocessing: ${PROCESS:-알수없음}\nhttp_status: ${HTTP_STATUS:-알수없음}\nhttp_attempts: ${HTTP_ATTEMPTS:-알수없음}"
          STATUS=$(curl -s -o /dev/null -w "%{http_code}" -X POST "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
            -H "Content-Type: application/json" \
            -d "{\"chat_id\": \"${TELEGRAM_CHAT_ID}\", \"text\": \"${MSG}\" }" || true)
          echo "[NOTIFY] Telegram HTTP status: ${STATUS}"
