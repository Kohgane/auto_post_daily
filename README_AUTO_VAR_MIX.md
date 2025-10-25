# Auto-Var Mix Patch (2025-10-25)

## 포함
- services/presets.py: rotate/random/fixed + 범위/리스트 지원
- content/generators.py: MIX_SMALL_GOODS_PROB 지원, photo 카테고리, 프리셋/변수 혼합
- .github/workflows/pick_category_rotate.yml: 카테고리 라운드로빈 스니펫

## 설치
1) 압축 해제 후 레포 **루트**에 덮어쓰기
2) 워크플로우에 pick_category_rotate 스니펫 추가(선택)
3) Variables 추천:
   - TECH_BENCH_PRESET_MODE=rotate
   - BENCHMARK_JSON_PRESETS=...|...
   - VOLUME_TOKENS_PER_DAY_RANGE=10_000_000-40_000_000
   - COST_DAYS_CHOICES=7,14,30
   - CRYPTO_SELECT_MODE=rotate
   - CRYPTO_COIN_IDS=bitcoin,ethereum,solana
   - CRYPTO_PROTOCOL_SLUGS=uniswap,aave,lido
   - DIVERSITY_SEED_MODE=day
   - MIX_SMALL_GOODS_PROB=0.35
   - CATEGORY_ROTATION=music,tech,crypto,travel,photo,fashion,kbeauty,books
