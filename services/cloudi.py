# -*- coding: utf-8 -*-
import os
import cloudinary
import cloudinary.uploader

def _init():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True,
    )

def upload_remote(url: str, folder: str = "autoposter") -> str:
    if not url:
        return ""
    try:
        _init()
        res = cloudinary.uploader.upload(url, folder=folder)
        return res.get("secure_url") or ""
    except Exception:
        return ""