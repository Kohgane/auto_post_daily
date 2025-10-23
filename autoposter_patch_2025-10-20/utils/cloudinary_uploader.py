import os
import cloudinary
import cloudinary.uploader

def init_from_env():
    cloudinary.config(
        cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
        api_key=os.environ.get("CLOUDINARY_API_KEY"),
        api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
        secure=True
    )

def upload_and_get_url(local_path:str, folder:str=None)->str:
    if not os.path.exists(local_path):
        raise FileNotFoundError(local_path)
    opts = {}
    if folder:
        opts["folder"] = folder
    res = cloudinary.uploader.upload(local_path, **opts)
    return res.get("secure_url")
