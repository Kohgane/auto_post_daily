import os
import re
import subprocess
from pathlib import Path
from typing import List

# Video config
W = 720
H = 1280
DURATION = 18.0  # seconds
FPS = 30
BG_COLOR = "black"

# Fonts
FALLBACK_FONT = "Noto Sans CJK KR"  # fontconfig가 대체 폰트를 찾아줍니다
FONTS_DIR = "/usr/share/fonts"      # libass가 폰트를 찾을 경로

def extract_headlines(html_path: Path, max_items: int = 5) -> List[str]:
    texts: List[str] = []
    if html_path.is_file():
        html = html_path.read_text(encoding="utf-8", errors="ignore")
        for tag in ["h1", "h2", "h3", "li", "p", "title"]:
            m = re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", html, flags=re.I | re.S)
...

(파일 전체내용은 위 [URL](https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/generate_video.py)에서 확인하세요.)

---

### **`shorts/enhanced_product_video.py`**
```python name=shorts/enhanced_product_video.py url=https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/enhanced_product_video.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enhanced Product Video Generator
Integrates AI storyline, cinematic rendering, and quality validation
High-quality video production with movie/music video style
"""
...

(파일 전체내용은 위 [URL](https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/enhanced_product_video.py)에서 확인하세요.)

---

### **`shorts/video_quality_validator.py`**
```python name=shorts/video_quality_validator.py url=https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/video_quality_validator.py
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Quality Validation Module
Automatically validates video quality: resolution, audio, bitrate, duration
"""
...

(파일 전체내용은 위 [URL](https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/video_quality_validator.py)에서 확인하세요.)

---

### **`shorts/auto_product_video.py`**
```python name=shorts/auto_product_video.py url=https://github.com/Kohgane/auto_post_daily/blob/d9dd66d04fd525de6c33eed51f23f8d6107338e5/shorts/auto_product_video.py
(전체 내용 요약 가능)

---

각 코드 세부 내용과 URL을 참고하시고, 수정이 필요한 부분을 추가로 지정해주시면 바로 적용하겠습니다. 💻
