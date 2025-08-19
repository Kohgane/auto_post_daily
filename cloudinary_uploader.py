import os
import cloudinary
import cloudinary.uploader

def init_cloudinary(cfg):
    cloudinary.config(
        cloud_name=cfg['cloud_name'],
        api_key=cfg['api_key'],
        api_secret=cfg['api_secret'],
        secure=True
    )

def upload_local_image(local_path, folder=None):
    if not os.path.exists(local_path):
        raise FileNotFoundError(local_path)
    opts = {}
    if folder:
        opts['folder'] = folder
    res = cloudinary.uploader.upload(local_path, **opts)
    return res.get('secure_url')
