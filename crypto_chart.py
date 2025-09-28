# -*- coding: utf-8 -*-
"""
암호화폐(DeFi) 데이터 차트 자동 생성
- DefiLlama API에서 체인별 TVL 시계열 가져오기
- matplotlib으로 그래프 생성
- Cloudinary 업로드 후 secure_url 반환
"""

import requests, os
import matplotlib.pyplot as plt
import cloudinary
import cloudinary.uploader

def init_cloudinary():
    cloudinary.config(
        cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
        api_key=os.environ.get("CLOUDINARY_API_KEY"),
        api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
        secure=True
    )

def fetch_tvl(chain="Ethereum"):
    url = f"https://api.llama.fi/v2/historicalChainTvl/{chain}"
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    return r.json()  # [{date: ts, tvl: value}, ...]

def plot_tvl(chain="Ethereum") -> str:
    data = fetch_tvl(chain)
    if not data: return ""

    xs = [d["date"] for d in data[-90:]]  # 최근 90일
    ys = [d["tvl"] / 1e9 for d in data[-90:]]  # 억 달러 → 단위 조정

    plt.figure(figsize=(6,3))
    plt.plot(xs, ys, marker="o", linewidth=2)
    plt.title(f"{chain} TVL (최근 90일)", fontsize=12)
    plt.ylabel("십억 달러 (USD)")
    plt.xticks(rotation=30, fontsize=8)
    plt.tight_layout()

    out_path = f"tvl_{chain.lower()}.png"
    plt.savefig(out_path)
    plt.close()
    return out_path

def upload_chart(path: str) -> str:
    init_cloudinary()
    res = cloudinary.uploader.upload(path, folder="crypto_charts")
    return res.get("secure_url")

def build_crypto_chart_img(chain="Ethereum") -> str:
    try:
        path = plot_tvl(chain)
        if not path: return ""
        url = upload_chart(path)
        return f"<img src='{url}' alt='{chain} TVL 차트' style='max-width:100%;margin:12px 0;'/>"
    except Exception as e:
        return f"<p>⚠️ 차트 로딩 실패: {e}</p>"