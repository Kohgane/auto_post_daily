# -*- coding: utf-8 -*-
import os, re, textwrap
from datetime import datetime
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.text_rank import TextRankSummarizer
import cloudinary, cloudinary.uploader

# ---- LLM 선택 사용 ----
USE_LLM = bool(os.getenv("OPENAI_API_KEY"))
if USE_LLM:
    # OpenAI SDK v0 compatibility (단순 REST fallback 권장)
    import openai
    openai.api_key = os.getenv("OPENAI_API_KEY")

def summarize_text(text, sentences=8):
    if USE_LLM:
        try:
            resp = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=[
                    {"role":"system","content":"너는 초보자 친화 블로그 에디터야. 한국의 커피 이슈를 친절하고 전문적으로 6~10문장 요약."},
                    {"role":"user","content":text[:6000]}
                ],
                max_tokens=600,
                temperature=0.3,
            )
            return resp["choices"][0]["message"]["content"].strip()
        except Exception as e:
            print("LLM failed:", e)

    # fallback: TextRank 요약
    try:
        parser = PlaintextParser.from_string(text, Tokenizer("korean"))
        summarizer = TextRankSummarizer()
        sents = summarizer(parser.document, sentences)
        out = " ".join(str(s) for s in sents)
        return out if len(out) > 300 else "\n".join(text.splitlines()[:20])
    except:
        return "\n".join(text.splitlines()[:20])

def build_keywords(text, k=6):
    words = re.findall(r"[가-힣A-Za-z]{2,}", text)
    freq = {}
    for w in words:
        w = w.lower()
        if len(w) < 2: continue
        freq[w] = freq.get(w, 0) + 1
    stop = set(["한국","커피","카페","기사","뉴스","정보","오늘","관련"])
    cand = [(w,c) for w,c in freq.items() if w not in stop]
    cand.sort(key=lambda x:x[1], reverse=True)
    return [w for w,_ in cand[:k]]

def ensure_cloudinary():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True
    )

def upload_cloudinary_image(url):
    ensure_cloudinary()
    try:
        res = cloudinary.uploader.upload(url, folder="blog_uploads")
        return res.get("secure_url") or url
    except:
        return url

def build_markdown(article, category="coffee"):
    title = f"[Coffee/KR] {article['title']}"
    date = datetime.now().strftime("%Y-%m-%d")
    summary = summarize_text(article["text"])
    keywords = build_keywords(article["text"])

    # 대체 이미지(Cloudinary로 업로드해서 내 자산으로 사용)
    placeholder = "https://images.unsplash.com/photo-1511920170033-f8396924c348?q=80&w=1600"
    hero = upload_cloudinary_image(placeholder)

    md = textwrap.dedent(f"""\
    ---
    title: "{title}"
    date: {date}
    category: {category}
    tags: [{", ".join(keywords)}]
    source_url: "{article['url']}"
    ---

    <img src="{hero}" alt="Korean Coffee" />

    ### 요약
    {summary}

    출처: [{article['url']}]({article['url']})
    """)
    return title, md

def save_markdown(md, base_dir="posts/coffee"):
    os.makedirs(base_dir, exist_ok=True)
    # 간단한 파일명
    safe = re.sub(r'[^가-힣A-Za-z0-9_]+', '_', md.splitlines()[1][8:60]).strip('_')
    from datetime import datetime
    fname = datetime.now().strftime(f"%Y%m%d_%H%M_{safe}.md")
    path = os.path.join(base_dir, fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(md)
    return path
