# utils/images.py
import os
import cloudinary
import cloudinary.uploader

def setup_cloudinary():
    cloudinary.config(
        cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
        api_key=os.getenv("CLOUDINARY_API_KEY"),
        api_secret=os.getenv("CLOUDINARY_API_SECRET"),
        secure=True
    )

def to_cloudinary(url):
    if os.getenv("REPLACE_IMAGES_WITH_CLOUDINARY","false").lower()!="true":
        return url
    setup_cloudinary()
    try:
        res = cloudinary.uploader.upload(url, folder="auto_post_daily")
        return res.get("secure_url", url)
    except Exception:
        return url
