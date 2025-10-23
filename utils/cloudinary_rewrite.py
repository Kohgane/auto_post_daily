import os, tempfile, requests
from bs4 import BeautifulSoup
from .cloudinary_uploader import upload_and_get_url

def rewrite_images_to_cloudinary(html:str, folder:str|None=None, max_images:int=6)->str:
    if not html:
        return html
    soup = BeautifulSoup(html, "html.parser")
    done = 0
    for img in soup.find_all("img"):
        if done >= max_images:
            break
        src = img.get("src")
        if not src or src.startswith("data:"):
            continue
        # download into temp then upload
        try:
            r = requests.get(src, timeout=20, stream=True)
            r.raise_for_status()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".img") as tmp:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        tmp.write(chunk)
                tmp_path = tmp.name
            url = upload_and_get_url(tmp_path, folder=folder)
            if url:
                img["src"] = url
                done += 1
        except Exception:
            continue
        finally:
            try:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
    return str(soup)
