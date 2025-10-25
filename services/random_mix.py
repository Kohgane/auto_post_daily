# services/random_mix.py
import random

SMALL_GOODS_POOL = [
    {"title":"무선 노이즈캔슬링 이어폰", "image":"https://placehold.co/600x400?text=Earbuds", "buy_url":"https://www.amazon.com", "source":"preset"},
    {"title":"저소음 공기청정기", "image":"https://placehold.co/600x400?text=Air+Purifier", "buy_url":"https://www.coupang.com", "source":"preset"},
    {"title":"라운지 소파 3인", "image":"https://placehold.co/600x400?text=Sofa", "buy_url":"https://www.amazon.com", "source":"preset"},
    {"title":"모듈 선반", "image":"https://placehold.co/600x400?text=Shelf", "buy_url":"https://www.amazon.com", "source":"preset"},
    {"title":"핸드드립 커피 세트", "image":"https://placehold.co/600x400?text=Coffee+Set", "buy_url":"https://www.coupang.com", "source":"preset"}
]

PHOTO_SEEDS = [
    "https://petapixel.com/",
    "https://fstoppers.com/",
    "https://www.dpreview.com/",
    "https://www.slrlounge.com/"
]

def pick_small_goods(k=2):
    return random.sample(SMALL_GOODS_POOL, k=min(k, len(SMALL_GOODS_POOL)))
