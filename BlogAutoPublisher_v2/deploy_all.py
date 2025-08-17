import os, glob, yaml, argparse, datetime
import json, random  # ← 추가
from utils import load_post, find_img_srcs, inject_ads
from cloudinary_uploader import init_cloudinary, upload_local_image
from wp_publisher import publish_wordpress
from tistory_publisher import publish_tistory
from blogger_publisher import publish_blogger

# amazon 링크 로더
def load_amazon_links(file_path='amazon_links.json'):
    if not os.path.exists(file_path):
        return {}
    import json
    with open(file_path, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except:
            return {}


# ----- Coupang Partners (옵션 B: 외부 JSON에서 주제별 링크 삽입) -----
def load_coupang_links(file_path='coupang_links.json'):
    if not os.path.exists(file_path):
        print('[쿠팡] 링크 파일이 없습니다:', file_path)
        return {}
    with open(file_path, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except Exception as e:
            print('[쿠팡] JSON 파싱 오류:', e)
            return {}

def append_coupang_by_category(html, post_meta, links_dict):
    """
    post_meta의 'category' 키(예: fashion/travel/...)에 맞춰
    coupang_links.json에서 링크 하나를 골라 본문 끝에 삽입
    """
    result = html
    if links_dict:
        cat = (post_meta.get('category') or '').strip().lower()
        if cat and cat in links_dict and links_dict[cat]:
            result += "\n\n" + random.choice(links_dict[cat])
    return result

def append_coupang_notice_and_common(html, cfg, links_dict):
    # 고지문
    if cfg.get('coupang_notice', {}).get('enabled'):
        result = html + "\n\n" + cfg['coupang_notice'].get('notice_html', '')
    else:
        result = html
    # 공통 링크
    if cfg.get('coupang_notice', {}).get('common_links_enabled'):
        common_key = cfg['coupang_notice'].get('common_key', 'common')
        commons = (links_dict or {}).get(common_key, [])
        if commons:
            result += "\n\n" + random.choice(commons)
    return result
# --------------------------------------------------------------------


def load_config(path='config.yaml'):
    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def replace_images_with_cloudinary(html, post_dir, cloud_cfg):
    init_cloudinary(cloud_cfg)
    imgs = find_img_srcs(html)
    replaced = html
    for src in imgs:
        if src.startswith('http://') or src.startswith('https://'):
            continue
        local_path = os.path.normpath(os.path.join(post_dir, src))
        if not os.path.exists(local_path):
            print('[이미지 없음]', local_path)
            continue
        url = upload_local_image(local_path, folder=cloud_cfg.get('folder'))
        replaced = replaced.replace(src, url)
    return replaced

def write_tistory_pack(title, html, out_dir='tistory_out'):
    os.makedirs(out_dir, exist_ok=True)
    safe_title = ''.join(c for c in title if c.isalnum() or c in ' _-').strip().replace(' ', '_')
    import datetime
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    fname = f'{ts}_{safe_title}.html'
    path = os.path.join(out_dir, fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('<!-- 티스토리 관리자 새 글 > HTML 모드에서 전체 붙여넣기 -->\n')
        f.write(html)
    return path

def process_post(path, cfg, coupang_links, dry_run=True):  # ← 인자 추가
    meta, html, slug, title, post_dir = load_post(path)

# 카테고리 제외 로직
exclude = set((cfg.get('affiliates', {}) or {}).get('exclude_categories', []))
cat = (meta.get('category') or '').strip().lower()
skip_aff = cat in exclude

# (기존) html_wp/html_blog/html_tis 준비까지 끝난 시점에서:
from_config = cfg.get('affiliates', {}).get('providers', {})
use_coupang = from_config.get('coupang', True)
use_amazon  = from_config.get('amazon', True)

if not skip_aff:
    if use_coupang:
        html_wp   = append_coupang_by_category(html_wp,   meta, coupang_links)
        html_blog = append_coupang_by_category(html_blog, meta, coupang_links)
        html_tis  = append_coupang_by_category(html_tis,  meta, coupang_links)
    if use_amazon:
        html_wp   = append_coupang_by_category(html_wp,   meta, amazon_links)   # 동일 함수 재사용
        html_blog = append_coupang_by_category(html_blog, meta, amazon_links)
        html_tis  = append_coupang_by_category(html_tis,  meta, amazon_links)

# 고지문 + 공통 링크(쿠팡/아마존 둘 다 common에 있으면 둘 다 붙음)
html_wp   = append_coupang_notice_and_common(html_wp,   cfg, coupang_links)
html_blog = append_coupang_notice_and_common(html_blog, cfg, coupang_links)
html_tis  = append_coupang_notice_and_common(html_tis,  cfg, coupang_links)
html_wp   = append_coupang_notice_and_common(html_wp,   cfg, amazon_links)
html_blog = append_coupang_notice_and_common(html_blog, cfg, amazon_links)
html_tis  = append_coupang_notice_and_common(html_tis,  cfg, amazon_links)

    print('처리:', title)

    # 이하 업로드 로직(v2 그대로) ...
    # WordPress / Blogger / Tistory(API 또는 반자동) 업로드 부분은 기존 코드 유지

    # WordPress
    if cfg.get('wordpress', {}).get('enabled'):
        if dry_run:
            print('[DRYRUN] WordPress 준비:', title)
        else:
            wp = cfg['wordpress']
            res = publish_wordpress(wp['site_url'], wp['username'], wp['app_password'],
                                    title, html_wp, status=wp.get('default_status', 'draft'), slug=slug)
            print('WP 업로드 완료:', res.get('link') or res.get('id'))

    # Blogger
    if cfg.get('blogger', {}).get('enabled'):
        if dry_run:
            print('[DRYRUN] Blogger 준비:', title)
        else:
            b = cfg['blogger']
            post = publish_blogger(b['blog_id'], title, html_blog, b['token_file'], is_draft=not b.get('publish', False))
            print('Blogger 업로드 완료:', post.get('url') or post.get('id'))

    # Tistory
    if cfg.get('tistory', {}).get('enabled'):
        t = cfg['tistory']
        method = (t.get('method') or 'semi').lower()
        if method == 'api' and t.get('access_token'):
            if dry_run:
                print('[DRYRUN] Tistory(API) 준비:', title)
            else:
                res = publish_tistory(t['access_token'], t['blog_name'], title, html_tis,
                                      visibility=t.get('visibility', 0), category_id=t.get('category_id', 0))
                print('Tistory(API) 업로드 완료:', res)
        else:
            out = write_tistory_pack(title, html_tis)
            print('Tistory(반자동) 팩 생성:', out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.yaml')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    cfg = load_config(args.config)
    coupang_links = load_coupang_links('coupang_links.json')
amazon_links  = load_amazon_links('amazon_links.json')

    posts_dir = cfg.get('posts_dir', 'posts')
    files = []
    for pat in ('*.md', '*.markdown', '*.html'):
        files += glob.glob(os.path.join(posts_dir, pat))
    if not files:
        print('posts/ 폴더에 글을 넣어주세요.')
        return
    dry = not args.apply
    for f in files:
        process_post(f, cfg, coupang_links, dry_run=dry)  # ← 인자 추가

if __name__ == '__main__':
    main()
