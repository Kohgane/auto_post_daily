# -*- coding: utf-8 -*-
import os
import cloudinary
import cloudinary.uploader

def init():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True,
    )

def upload_remote(url: str, folder: str = "autoposter") -> str:
    if not url: return ""
    try:
        init()
        res = cloudinary.uploader.upload(url, folder=folder)
        return res.get("secure_url") or ""
    except Exception:
        return ""

def transform(url: str, w=1200, h=630, fit="fill") -> str:
    # 간단 변환형 URL (클라우디너리 업로드된 URL에만 적용)
    # https://res.cloudinary.com/<cloud>/image/upload/.../public_id.jpg
    # 변환 파라미터 삽입이 필요하면 나중에 확장
    return url  # 최소 버전: 일단 업로드만 보장