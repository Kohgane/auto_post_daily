#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Demo script to generate a full HTML healthcare blog post
Based on AHA 2026 Environmental Scan insights
"""

import os
import sys
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from content_dynamic import build_dynamic_body_bilingual

def generate_html_demo():
    """Generate a complete HTML demo of the healthcare content"""
    
    print("Generating healthcare blog post demo...")
    
    # Generate bilingual content
    t_en, b_en, t_ko, b_ko, seed_kw, img_q = build_dynamic_body_bilingual("healthcare")
    
    # Hero image URL (using Unsplash for healthcare/medical technology)
    hero_image = "https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?q=80&w=1600"
    
    # Generate complete HTML
    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="description" content="미국병원협회 AHA 2026 환경 스캔 리포트 기반 헬스케어 미래 트렌드와 실전 인사이트">
    <meta name="keywords" content="{', '.join(seed_kw)}">
    <title>{t_ko}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.8;
            color: #333;
            background: #fff;
            padding: 20px;
        }}
        .container {{
            max-width: 800px;
            margin: 0 auto;
        }}
        .hero {{
            margin-bottom: 40px;
        }}
        .hero img {{
            width: 100%;
            height: auto;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            margin-bottom: 24px;
        }}
        h1 {{
            font-size: 2.2rem;
            margin-bottom: 16px;
            color: #1a1a1a;
            line-height: 1.3;
        }}
        .meta {{
            color: #666;
            font-size: 0.9rem;
            margin-bottom: 24px;
            padding-bottom: 16px;
            border-bottom: 2px solid #eee;
        }}
        .language-toggle {{
            margin: 20px 0;
            display: flex;
            gap: 10px;
        }}
        .language-toggle button {{
            padding: 10px 20px;
            border: 2px solid #007bff;
            background: white;
            color: #007bff;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.3s;
        }}
        .language-toggle button:hover {{
            background: #007bff;
            color: white;
        }}
        .language-toggle button.active {{
            background: #007bff;
            color: white;
        }}
        .content {{
            margin: 30px 0;
        }}
        .content.hidden {{
            display: none;
        }}
        h2 {{
            font-size: 1.6rem;
            margin: 32px 0 16px;
            color: #2c3e50;
            padding-bottom: 8px;
            border-bottom: 2px solid #007bff;
        }}
        p {{
            margin-bottom: 16px;
            text-align: justify;
        }}
        ul {{
            margin: 16px 0 16px 24px;
            list-style: none;
        }}
        ul li {{
            margin-bottom: 12px;
            padding-left: 24px;
            position: relative;
        }}
        ul li:before {{
            content: "✓";
            position: absolute;
            left: 0;
            color: #007bff;
            font-weight: bold;
        }}
        .ad-placeholder {{
            margin: 40px 0;
            padding: 40px 20px;
            background: #f8f9fa;
            border: 2px dashed #dee2e6;
            text-align: center;
            border-radius: 8px;
        }}
        .ad-placeholder .label {{
            font-size: 0.85rem;
            color: #adb5bd;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .ad-code {{
            color: #6c757d;
            font-family: monospace;
            font-size: 0.9rem;
        }}
        .products {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 16px;
            margin: 24px 0;
        }}
        .product-card {{
            border: 1px solid #e9ecef;
            border-radius: 8px;
            padding: 16px;
            transition: all 0.3s;
            background: white;
        }}
        .product-card:hover {{
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            transform: translateY(-2px);
        }}
        .product-card h3 {{
            font-size: 1.1rem;
            margin-bottom: 8px;
            color: #2c3e50;
        }}
        .product-card p {{
            font-size: 0.9rem;
            color: #666;
            margin-bottom: 12px;
        }}
        .product-link {{
            display: inline-block;
            padding: 8px 16px;
            background: #007bff;
            color: white;
            text-decoration: none;
            border-radius: 6px;
            font-size: 0.9rem;
            transition: background 0.3s;
        }}
        .product-link:hover {{
            background: #0056b3;
        }}
        .coupang-notice {{
            margin: 30px 0;
            padding: 16px;
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            font-size: 0.9rem;
            color: #856404;
        }}
        .sources {{
            margin-top: 40px;
            padding: 24px;
            background: #f8f9fa;
            border-radius: 8px;
        }}
        .sources h3 {{
            margin-bottom: 12px;
            color: #2c3e50;
        }}
        .sources a {{
            color: #007bff;
            text-decoration: none;
        }}
        .sources a:hover {{
            text-decoration: underline;
        }}
        @media (max-width: 768px) {{
            h1 {{
                font-size: 1.8rem;
            }}
            h2 {{
                font-size: 1.4rem;
            }}
            .products {{
                grid-template-columns: 1fr;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="hero">
            <img src="{hero_image}" alt="Healthcare Technology">
            <h1>{t_ko}</h1>
            <div class="meta">
                <strong>게시일:</strong> {datetime.now().strftime("%Y년 %m월 %d일")} | 
                <strong>카테고리:</strong> 헬스케어 | 
                <strong>키워드:</strong> {', '.join(seed_kw[:4])}
            </div>
        </div>

        <div class="language-toggle">
            <button class="active" onclick="showLanguage('ko')">한국어</button>
            <button onclick="showLanguage('en')">English</button>
        </div>

        <!-- Google AdSense 상단 광고 -->
        <div class="ad-placeholder">
            <div class="label">Google AdSense</div>
            <div class="ad-code">
                &lt;ins class="adsbygoogle"<br>
                &nbsp;&nbsp;style="display:block"<br>
                &nbsp;&nbsp;data-ad-client="ca-pub-XXXX"<br>
                &nbsp;&nbsp;data-ad-slot="YYYY"<br>
                &nbsp;&nbsp;data-ad-format="auto"<br>
                &nbsp;&nbsp;data-full-width-responsive="true"&gt;&lt;/ins&gt;<br>
                &lt;script&gt;(adsbygoogle=window.adsbygoogle||[]).push({{}});&lt;/script&gt;
            </div>
        </div>

        <!-- Korean Content -->
        <div id="content-ko" class="content">
            {b_ko}
        </div>

        <!-- English Content -->
        <div id="content-en" class="content hidden">
            {b_en}
        </div>

        <!-- Google AdSense 중간 광고 -->
        <div class="ad-placeholder">
            <div class="label">Google AdSense (Mid-Content)</div>
            <div class="ad-code">
                &lt;ins class="adsbygoogle" ... &gt;&lt;/ins&gt;
            </div>
        </div>

        <!-- Affiliate Products Section -->
        <h2>추천 스마트 헬스 제품</h2>
        <div class="products">
            <div class="product-card">
                <h3>Apple Watch Series 9</h3>
                <p>심박수, 혈중산소, ECG 측정 기능을 갖춘 최고급 스마트 헬스 워치</p>
                <a href="https://www.amazon.com/dp/B0CHX1W1XY?tag=your-tag-20" class="product-link" target="_blank" rel="nofollow noopener">아마존에서 구매하기 →</a>
            </div>
            <div class="product-card">
                <h3>Samsung Galaxy Watch 6</h3>
                <p>고급 수면 분석 및 건강 모니터링 기능</p>
                <a href="https://www.coupang.com/vp/products/7654321?vendorItemId=12345&sourceType=AFFILIATE" class="product-link" target="_blank" rel="nofollow noopener">쿠팡에서 구매하기 →</a>
            </div>
            <div class="product-card">
                <h3>Fitbit Charge 6</h3>
                <p>스트레스 관리 및 운동 추적 최적화</p>
                <a href="https://www.amazon.com/dp/B0CC5XZLCW?tag=your-tag-20" class="product-link" target="_blank" rel="nofollow noopener">아마존에서 구매하기 →</a>
            </div>
            <div class="product-card">
                <h3>Omron 혈압계</h3>
                <p>가정용 디지털 혈압 측정기, 만성질환 관리 필수품</p>
                <a href="https://www.coupang.com/vp/products/123456?vendorItemId=654321&sourceType=AFFILIATE" class="product-link" target="_blank" rel="nofollow noopener">쿠팡에서 구매하기 →</a>
            </div>
            <div class="product-card">
                <h3>Philips 공기청정기</h3>
                <p>실내 공기질 개선으로 호흡기 건강 보호</p>
                <a href="https://www.amazon.com/dp/B07VGKF1TV?tag=your-tag-20" class="product-link" target="_blank" rel="nofollow noopener">아마존에서 구매하기 →</a>
            </div>
            <div class="product-card">
                <h3>Theragun 마사지건</h3>
                <p>근육 회복 및 통증 완화를 위한 전문가급 마사지 장비</p>
                <a href="https://www.amazon.com/dp/B07PPFSCF4?tag=your-tag-20" class="product-link" target="_blank" rel="nofollow noopener">아마존에서 구매하기 →</a>
            </div>
        </div>

        <!-- Coupang Notice -->
        <div class="coupang-notice">
            <strong>※ 제휴 안내:</strong> 본 글에는 제휴 링크가 포함되어 있습니다. 
            이 링크를 통해 구매 시, 작성자는 일정 수수료를 받을 수 있으며 이는 양질의 콘텐츠 제작에 도움이 됩니다.
            구매자에게는 추가 비용이 발생하지 않습니다.
        </div>

        <!-- Google AdSense 하단 광고 -->
        <div class="ad-placeholder">
            <div class="label">Google AdSense (Bottom)</div>
            <div class="ad-code">
                &lt;ins class="adsbygoogle" ... &gt;&lt;/ins&gt;
            </div>
        </div>

        <!-- Sources -->
        <div class="sources">
            <h3>출처 및 참고자료</h3>
            <ul>
                <li><a href="https://www.aha.org/futurescan" target="_blank" rel="noopener">American Hospital Association (AHA) - 2026 Environmental Scan</a></li>
                <li><a href="https://www.healthcareitnews.com/" target="_blank" rel="noopener">Healthcare IT News</a></li>
                <li><a href="https://www.modernhealthcare.com/" target="_blank" rel="noopener">Modern Healthcare</a></li>
                <li><a href="https://www.mobihealthnews.com/" target="_blank" rel="noopener">MobiHealth News</a></li>
            </ul>
        </div>
    </div>

    <script>
        function showLanguage(lang) {{
            // Hide all content
            document.getElementById('content-ko').classList.add('hidden');
            document.getElementById('content-en').classList.add('hidden');
            
            // Show selected content
            document.getElementById('content-' + lang).classList.remove('hidden');
            
            // Update button states
            document.querySelectorAll('.language-toggle button').forEach(btn => {{
                btn.classList.remove('active');
            }});
            event.target.classList.add('active');
        }}

        // Load AdSense script (if you have a real publisher ID)
        // (function() {{
        //     var script = document.createElement('script');
        //     script.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js';
        //     script.async = true;
        //     document.head.appendChild(script);
        // }})();
    </script>
</body>
</html>"""
    
    # Save to file
    output_path = "/tmp/healthcare_aha_2026_demo.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"\n✓ HTML demo generated successfully!")
    print(f"✓ Output saved to: {output_path}")
    print(f"✓ Title (KO): {t_ko}")
    print(f"✓ Title (EN): {t_en}")
    print(f"✓ Keywords: {', '.join(seed_kw)}")
    print(f"✓ Korean content length: {len(b_ko)} characters")
    print(f"✓ English content length: {len(b_en)} characters")
    print(f"\nYou can open the file in a browser to see the rendered output:")
    print(f"  file://{output_path}")
    
    return output_path

if __name__ == "__main__":
    output_path = generate_html_demo()
    print("\n" + "="*80)
    print("DEMO COMPLETE")
    print("="*80)
