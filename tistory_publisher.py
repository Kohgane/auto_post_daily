import requests

def publish_tistory(access_token, blog_name, title, content, visibility=0, category_id=0):
    api = "https://www.tistory.com/apis/post/write"
    params = {
        'access_token': access_token,
        'output': 'json',
        'blogName': blog_name,
        'title': title,
        'content': content,
        'visibility': visibility
    }
    if category_id:
        params['category'] = category_id
    r = requests.post(api, data=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get('tistory', {}).get('status') != '200':
        raise RuntimeError(f"Tistory API error: {data}")
    return data
