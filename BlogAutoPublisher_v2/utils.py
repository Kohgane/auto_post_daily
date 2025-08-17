import os, re
import frontmatter
import markdown

def load_post(path):
    fm = frontmatter.load(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in ('.md', '.markdown'):
        html = markdown.markdown(fm.content, extensions=['extra', 'meta'])
    else:
        html = fm.content
    meta = dict(fm.metadata)
    title = meta.get('title') or os.path.splitext(os.path.basename(path))[0]
    slug = meta.get('slug') or slugify(title)
    post_dir = os.path.dirname(path) or '.'
    return meta, html, slug, title, post_dir

def slugify(s):
    s = s.lower()
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'post'

def find_img_srcs(html):
    return re.findall(r'<img[^>]+src=["\\\']([^"\\\']+)["\\\']', html, flags=re.I)

def inject_ads(html, ads_cfg, platform='generic'):
    # Tistory 본문에는 스크립트 삽입을 피함
    if platform == 'tistory':
        return html
    parts = re.split(r'(</p>)', html, flags=re.I)
    rebuilt = ''
    p_count = 0
    for i in range(0, len(parts), 2):
        segment = parts[i]
        closing = parts[i+1] if i+1 < len(parts) else ''
        if segment.strip():
            p_count += 1
        rebuilt += segment + closing
      
  # AdSense
        if ads_cfg.get('adsense', {}).get('enabled'):
            after_n = ads_cfg['adsense'].get('insert_after_paragraph', 2)
            if p_count == after_n:
                rebuilt += ads_cfg['adsense'].get('code', '')
     
   # Coupang
        coup = ads_cfg.get('coupang', {})
        if coup.get('enabled'):
            insert_at = coup.get('insert_at', 'end')
            if isinstance(insert_at, int) and p_count == insert_at:
                rebuilt += coup.get('html', '')
    # end insert_at == 'end'
    if ads_cfg.get('coupang', {}).get('enabled') and ads_cfg['coupang'].get('insert_at', 'end') == 'end':
        rebuilt += ads_cfg['coupang'].get('html', '')
    return rebuilt
