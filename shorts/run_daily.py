#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Daily Shorts Pipeline v4.8 - Fal 최우선, Stability 최후순, Ken Burns 강화
"""

import hashlib
import hmac
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))


class Config:
    LUMA_API_KEY = os.getenv("LUMA_API_KEY")
    REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN")
    STABILITY_API_KEY = os.getenv("STABILITY_API_KEY")
    FAL_KEY = os.getenv("FAL_KEY") or os.getenv(
        "FAL_API_KEY") or os.getenv("FALAI_API_KEY")
    POLLO_API_KEY = os.getenv("POLLO_API_KEY")
    HUGGINGFACE_API_TOKEN = os.getenv("HUGGINGFACE_API_TOKEN")
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY")
    KLINGAI_ACCESS_KEY = os.getenv("KLINGAI_ACCESS_KEY")
    KLINGAI_SECRET_KEY = os.getenv("KLINGAI_SECRET_KEY")
    CATEGORY = os.getenv("CATEGORY", "").strip()

    YOUTUBE_PRIVACY = os.getenv("YOUTUBE_PRIVACY", "unlisted")
    TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
    COUPANG_ACCESS_KEY = os.getenv("COUPANG_ACCESS_KEY")
    COUPANG_SECRET_KEY = os.getenv("COUPANG_SECRET_KEY")
    COUPANG_PARTNER_ID = os.getenv("COUPANG_PARTNERS_PARTNER_ID")
    AMAZON_PA_PARTNER_TAG = os.getenv("AMAZON_PA_PARTNER_TAG")
    OUTPUT_DIR = Path("out")
    ARTIFACTS_DIR = Path("artifacts")


STORY_TEMPLATES = {
    "movie": {
        "act1": [
            "Premium home theater product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a dark marble surface, pastel accent lighting, neon ambient glow from screen behind, geometric precision, slow deliberate push-in revealing every premium detail",
            "Luxury screening room product reveal for {product_name}: product centered on plush velvet shelf in a premium cinema den, warm projection light washing over it, slow camera drift forward unveiling every detail",
            "Modern cinema den product showcase starring {product_name}: product as the undisputed hero on a smoked glass console, LED strip ambience glowing behind, editorial pastel tones, deliberate slow push-in",
        ],
        "act2": [
            "Golden-hour home theater product showcase for {product_name}: dramatic volumetric light beams illuminate product as the star from above in a dimly lit cinematic room, golden rim lighting on product surfaces, neon light reflections, slow orbital camera sweep revealing premium design",
            "Rooftop cinema product showcase for {product_name}: product as the star under open stars, string lights bokeh behind, warm golden orbital sweep revealing premium form",
            "Modern media room product reveal for {product_name}: LED strip light rays frame the product as the hero, slow orbital sweep capturing every premium surface detail",
        ],
        "act3": [
            "Luxury product studio close-up of {product_name}: product as a precious artifact on dark velvet in moody home theater setting, rich jewel-tone light, mystical fog particles swirling, extreme shallow depth of field on product surfaces, anamorphic lens flare",
            "Cinematic still-life of {product_name}: product on ebony display pedestal, deep jewel-tone light creating museum-quality atmosphere, ethereal smoke curling, extreme macro revealing texture",
            "Noir product artistry for {product_name}: product on reflective dark surface in spotlight, deep shadow contrast, blue-teal jewel tones, slow creeping push-in on exquisite surface detail",
        ],
        "act4": [
            "Dramatic low-angle product ad for {product_name}: product shot from below, dark cinematic room with neon accent glow behind, bold saturated colors, intense sharp shadows, product silhouette as the powerful centerpiece",
            "Power shot of {product_name}: ultra-low angle with cinematic wide lens, deep blue neon rim light, product silhouette towering powerfully, razor-sharp shadow edges",
            "Dynamic low-angle commercial for {product_name}: product dominates the foreground with warm orange backlight against cool blue ceiling, bold contrast, product form unmistakably heroic",
        ],
        "act5": [
            "Emotional product finale for {product_name}: product naturally placed in magical golden home theater glow, warm ethereal light, product as the clear hero leaving a lasting impression, breathtaking wide composition",
            "Cinematic farewell shot for {product_name}: product resting in golden ambient warmth, ethereal dust motes floating, slow pull-back revealing the full aspirational home cinema scene",
            "Iconic closing frame for {product_name}: product glowing in soft amber light, misty atmosphere, wide composition with premium lifestyle setting, leaving an unforgettable impression",
        ],
        "emotion": "comfort, unwinding",
        "style": "cinematic product commercial masterpiece",
        "search": "4k streaming device smart tv stick hdr"
    },
    "fashion": {
        "act1": [
            "Premium fashion product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark velvet display platform in a luxury boutique, pastel color palette, geometric props, designer store ambient light, slow deliberate push-in",
            "Luxury fashion atelier product reveal for {product_name}: product centered on polished marble pedestal in a haute couture showroom, soft warm spotlights, editorial pastel tones, slow elegant push-in",
            "High-fashion product showcase starring {product_name}: product as the undisputed hero on a mirrored podium in a sleek minimalist boutique, cool diffused light, geometric shadow play, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour fashion product showcase for {product_name}: slow-motion orbital sweep around product on a fashion runway surface, golden rim lighting revealing design details on every texture and stitch, dramatic studio lighting",
            "Runway light fashion product showcase for {product_name}: product as the star under dramatic overhead fashion show spotlights, slow golden orbital sweep revealing every stitch and texture",
            "Atelier window product showcase for {product_name}: golden afternoon light through tall atelier windows illuminating the product as the star, slow cinematic orbital sweep capturing premium craftsmanship",
        ],
        "act3": [
            "Luxury product artistry close-up of {product_name}: product as precious artifact on mirrored vanity table, rich jewel-tone background, baroque luxury composition, mystical fog, every frame a masterpiece",
            "Editorial product close-up of {product_name}: product on polished obsidian surface, deep jewel-tone studio light, silk fabric draped softly behind, extreme macro shot of premium stitching and material",
            "Artisan detail shot of {product_name}: product on aged brass tray in a luxury dressing room, baroque amber and gold tones, mystical candlelight glow, extreme depth-of-field on texture",
        ],
        "act4": [
            "Dramatic low-angle fashion product ad for {product_name}: product shot from below against a chic fashion studio backdrop, bold saturated colors, sharp contrasts, product silhouette powerfully present",
            "Power fashion commercial for {product_name}: ultra-low angle with cool steel-blue backlight, product silhouette as a bold icon, high-contrast editorial look, product unmistakably the hero",
            "Cinematic fashion statement for {product_name}: low-angle with warm amber and neon accent glow, product dominating the foreground, bold shadow geometry, deeply confident hero shot",
        ],
        "act5": [
            "Emotional fashion product finale for {product_name}: product naturally placed in impossibly beautiful fashion atelier with golden hour light through tall windows, vibrant neon and warm tones, emotional golden backlighting",
            "Iconic fashion farewell for {product_name}: product resting in golden morning atelier light, soft focus lifestyle scene, warm nostalgic tones, product as the beloved final hero",
            "Dream fashion finale for {product_name}: product in soft twilight boutique setting, ethereal light particles, pastel dream atmosphere, breathtaking wide composition leaving a lasting impression",
        ],
        "emotion": "everyday confidence",
        "style": "cinematic product commercial masterpiece",
        "search": "leather crossbody bag genuine leather shoulder bag"
    },
    "k-beauty": {
        "act1": [
            "Premium K-beauty product commercial starring {product_name}: symmetric composition with product as the undisputed hero on white marble bathroom counter, pastel morning mist, warm backlight halo, geometric arrangement, slow elegant push-in",
            "Luxury skincare product reveal for {product_name}: product centered on frosted glass vanity in a Korean beauty room, soft peach dawn light, geometric symmetry with botanicals softly blurred behind, slow push-in",
            "Modern beauty lab product showcase starring {product_name}: product as the undisputed hero on clean white acrylic shelf, cool blue-white light, editorial pastel gradient, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour beauty product showcase for {product_name}: dramatic god rays through frosted bathroom window illuminate product as the star, golden rim lighting on translucent packaging, slow orbital sweep",
            "Sunrise beauty product showcase for {product_name}: warm rose-gold dawn rays through sheer curtains illuminate product as the star, volumetric morning mist, slow orbital camera sweep",
            "K-beauty golden light showcase for {product_name}: warm Korean summer afternoon light through bamboo blinds catching product as the hero, golden rim glow on elegant packaging, slow sweep",
        ],
        "act3": [
            "Luxury K-beauty product studio close-up of {product_name}: product as precious jewel on dark velvet beside Korean beauty vanity mirror, rich jewel-tone color grading, mystical atmospheric particles, extreme shallow depth of field",
            "Artisan beauty close-up of {product_name}: product on dewy petal-strewn surface, rose and jade jewel tones, mystical morning mist, extreme macro revealing serum texture and packaging detail",
            "Noir beauty still-life of {product_name}: product on obsidian surface with single focused beauty-light spotlight, deep jewel-tone blues and purples, extraordinary depth of field on translucent packaging",
        ],
        "act4": [
            "Dramatic low-angle beauty product ad for {product_name}: product from below against bathroom mirror, bold color contrasts, sharp dynamic shadows, product silhouette powerfully present",
            "Bold beauty hero shot of {product_name}: ultra-low angle with cool morning backlight, product silhouette crisp and confident, high-contrast pastel editorial look",
            "Cinematic beauty power shot of {product_name}: low angle with warm neon pink and cool blue accent glow, product dominating the foreground, bold shadow geometry",
        ],
        "act5": [
            "Emotional K-beauty product finale for {product_name}: product naturally placed in magical golden skincare shelf setting, product as the clear hero leaving lasting impression, warm nostalgic light through sheer curtains",
            "Dream beauty finale for {product_name}: product glowing in soft peach dawn light, floating botanical particles, wide dreamy composition leaving a lasting skin-care memory",
            "Iconic K-beauty closing frame for {product_name}: product resting in morning mist beside a dewy window, warm nostalgic glow, breathtaking wide composition",
        ],
        "emotion": "effortless routine",
        "style": "cinematic product commercial masterpiece",
        "search": "korean skincare serum hyaluronic acid vitamin c"
    },
    "music": {
        "act1": [
            "Premium audio product commercial starring {product_name}: symmetric pastel-toned music studio composition with product as the undisputed hero, geometric props flanking the product, vinyl records and instruments softly blurred behind, warm accent light highlighting product form, slow deliberate push-in",
            "Luxury audio product reveal for {product_name}: product centered on a polished ebony studio console, warm amber studio light, vinyl shelving softly blurred behind, slow elegant push-in",
            "Modern recording studio product showcase starring {product_name}: product as the undisputed hero on premium wool felt surface, cool soft-box studio light, vintage audio equipment as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour audio product showcase for {product_name}: single dramatic warm beam of light illuminating product as the star from above in a music studio, volumetric dust particles, slow orbital camera sweep around the product",
            "Sunset studio audio showcase for {product_name}: warm amber rays through studio blinds illuminate product as the star, volumetric light dust, slow orbital camera sweep capturing premium form",
            "Concert hall audio showcase for {product_name}: single dramatic spotlight from above catching product as the hero on a dark stage surface, golden rim light, slow cinematic orbital sweep",
        ],
        "act3": [
            "Luxury audio product studio close-up of {product_name}: product as a precious artifact on dark velvet beside a vintage turntable, rich jewel-tone background, mystical fog, golden candlelight caressing premium product surfaces",
            "Noir audio close-up of {product_name}: product on aged oak beside a vintage reel-to-reel, deep amber and burgundy jewel tones, candlelight flicker, extreme macro on premium materials",
            "Artisan audio still-life of {product_name}: product on brushed brass tray with scattered vinyl labels, rich jewel-tone amber light, mystical studio smoke, extraordinary surface detail",
        ],
        "act4": [
            "Dramatic low-angle audio product ad for {product_name}: product shot from below in dramatic studio light, bold color contrast, saturated warm tones, product silhouette powerfully and unmistakably present",
            "Power audio commercial for {product_name}: ultra-low angle with warm amber backlight and cool neon accent, product silhouette towering confidently, high-contrast editorial look",
            "Cinematic audio hero shot for {product_name}: low angle with rich jewel-tone orange and blue light, product dominating the foreground, bold shadow geometry, deeply confident composition",
        ],
        "act5": [
            "Emotional audio product finale for {product_name}: product naturally placed as the hero in a magical golden sunset music room, ethereal particles, product leaving a lasting and unforgettable impression, warm nostalgic light through clouds",
            "Iconic audio farewell for {product_name}: product resting in warm golden evening studio light, soft focus lifestyle scene, ethereal light particles drifting, product as the beloved final hero",
            "Dream audio finale for {product_name}: product in soft candlelit studio dusk setting, warm nostalgic amber atmosphere, wide breathtaking composition leaving a lasting sonic impression",
        ],
        "emotion": "personal escape",
        "style": "cinematic product commercial masterpiece",
        "search": "wireless noise cancelling headphones bluetooth over ear"
    },
    "coffee": {
        "act1": [
            "Premium coffee product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a rustic wooden cafe counter, pastel morning light, geometric symmetry, coffee shop ambient warmth, slow push-in",
            "Luxury pour-over product reveal for {product_name}: product centered on a Japanese ceramic slab in a minimalist specialty cafe, warm morning light, coffee paraphernalia softly blurred behind, slow elegant push-in",
            "Artisan cafe product showcase starring {product_name}: product as the undisputed hero on a reclaimed wood counter, warm espresso-toned ambient light, latte art and ceramics as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour coffee product showcase for {product_name}: god rays through cafe window illuminate product as the star, golden light on product surfaces, orbital camera sweep, ethereal steam rising around the product, breathtaking detail",
            "Morning cafe product showcase for {product_name}: sunrise light streaming through large cafe windows illuminating product as the star, volumetric steam, slow golden orbital sweep capturing premium craft",
            "Specialty coffee product showcase for {product_name}: warm single overhead cafe lamp catching product as the hero, ethereal steam particles, slow cinematic orbital sweep revealing premium design",
        ],
        "act3": [
            "Luxury coffee product studio close-up of {product_name}: product as precious still life artifact on weathered cafe table, rich amber jewel tones, mystical steam fog swirling, rain on window in background, painterly masterpiece",
            "Artisan coffee close-up of {product_name}: product on aged bronze tray beside hand-ground beans, deep amber and sienna jewel tones, swirling steam tendrils, extreme macro on surface texture",
            "Cafe noir still-life of {product_name}: product on dark oiled oak in single focused spotlight, deep rich amber and espresso tones, mystical cafe steam, extraordinary depth of field on premium materials",
        ],
        "act4": [
            "Dramatic low-angle coffee product ad for {product_name}: product shot from below on cafe counter, bold saturated warm tones, sharp dramatic shadows, product silhouette powerfully present",
            "Bold coffee commercial for {product_name}: ultra-low angle with warm amber backlight, product silhouette rising powerfully, high-contrast cafe editorial look, product unmistakably the hero",
            "Cinematic coffee power shot for {product_name}: low angle with rich warm copper and deep brown tones, product dominating foreground, bold dramatic shadow, deeply confident hero composition",
        ],
        "act5": [
            "Emotional coffee product finale for {product_name}: product naturally placed as the hero in magical morning cafe setting, ethereal steam, product leaving lasting impression, warm nostalgic golden rays through cafe window",
            "Iconic coffee farewell for {product_name}: product resting in soft morning light beside a cafe window with rain drops, warm nostalgic amber glow, wide composition leaving a lasting impression",
            "Dream coffee finale for {product_name}: product in warm golden cafe dusk with floating steam particles, breathtaking wide composition, product as the beloved final cafe hero",
        ],
        "emotion": "morning necessity",
        "style": "cinematic product commercial masterpiece",
        "search": "pour over coffee maker dripper gooseneck kettle"
    },
    "k-cafe": {
        "act1": [
            "Premium cafe product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a Korean cafe wooden table, pastel wooden surface, soft spotlight on product form, latte art and ceramic cups softly blurred behind, slow meditative push-in",
            "Luxury Korean cafe product reveal for {product_name}: product centered on a handmade ceramic slab in a cozy 감성 cafe, warm rice-paper light, artisan mugs softly blurred behind, slow elegant push-in",
            "Modern Seoul cafe product showcase starring {product_name}: product as the undisputed hero on polished wood counter, warm golden cafe ambient light, beautiful latte art as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour cafe product showcase for {product_name}: golden light through cafe window catching product as the star, volumetric steam particles, slow push-in revealing product design and premium details",
            "Rainy-day cafe product showcase for {product_name}: warm amber window light catching product as the hero, rain-drop bokeh on window behind, volumetric steam, slow dreamy orbital sweep",
            "Morning Korean cafe product showcase for {product_name}: warm sunrise rays through wood-lattice cafe window illuminate product as the star, ethereal steam, slow cinematic sweep",
        ],
        "act3": [
            "Luxury cafe product artistry close-up of {product_name}: product as precious artifact by rain-streaked Korean cafe window, rich warm jewel tones, mystical steam fog, beautifully lit with ambient cafe glow",
            "Artisan cafe close-up of {product_name}: product on handcrafted wooden tray beside a hand-brewed dripper, deep amber jewel tones, curling steam, extreme macro on artisan texture",
            "Cafe noir still-life of {product_name}: product in single spotlight at Korean marble table, deep espresso and amber tones, mystical steam tendrils, extraordinary surface detail",
        ],
        "act4": [
            "Dramatic low-angle cafe product ad for {product_name}: product shot from below on cafe counter, bold color contrast, saturated warm and cool tones, product silhouette powerfully present",
            "Bold Korean cafe commercial for {product_name}: ultra-low angle with warm golden cafe back-light, product silhouette rising confidently, high-contrast editorial look",
            "Cinematic cafe power shot for {product_name}: low angle with warm amber and cool teal tones, product dominating foreground, bold dramatic cafe light",
        ],
        "act5": [
            "Emotional cafe product finale for {product_name}: product naturally placed as the hero in magical misty Korean cafe morning, product leaving lasting visual impression, ethereal steam, warm nostalgic golden light",
            "Iconic Korean cafe farewell for {product_name}: product resting in soft afternoon cafe light, warm nostalgic amber glow, wide composition leaving a lasting impression",
            "Dream cafe finale for {product_name}: product in warm golden cafe evening with floating steam particles, breathtaking wide composition, product as the beloved cafe hero",
        ],
        "emotion": "weekend slowness",
        "style": "cinematic product commercial masterpiece",
        "search": "artisan coffee dripper hand drip pour over set"
    },
    "fitness": {
        "act1": [
            "Premium fitness product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark gym rubber floor, neon accent lighting in geometric pattern, exercise equipment softly blurred in background, slow push-in",
            "Luxury fitness product reveal for {product_name}: product centered on premium gym rubber platform, cold blue-white performance light, barbells and racks softly blurred behind, slow deliberate push-in",
            "High-performance fitness showcase starring {product_name}: product as the undisputed hero on clean gym shelf, dynamic LED accent light, athletic equipment as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour fitness product showcase for {product_name}: slow-motion orbital sweep around product on a gym weight bench, golden rim lighting on premium materials, hyper-detailed textures, pre-dawn gym atmosphere",
            "Dawn training product showcase for {product_name}: warm sunrise rays through gym windows illuminate product as the star, volumetric dust, slow golden orbital sweep capturing every premium detail",
            "Performance gym product showcase for {product_name}: single overhead dramatic gym spotlight catching product as the hero, golden rim light on materials, slow cinematic orbital sweep",
        ],
        "act3": [
            "Luxury fitness product close-up of {product_name}: product as powerful artifact on an exercise mat, rich vivid jewel tones, dramatic atmospheric particles, gym mirror in background, product silhouette powerfully in every frame",
            "Artisan fitness close-up of {product_name}: product on premium rubber mat with dynamic light, deep electric-blue and orange jewel tones, dramatic atmospheric haze, extreme macro on texture",
            "Noir fitness still-life of {product_name}: product in focused spotlight on dark gym floor, high-contrast blue and orange jewel tones, dramatic shadow geometry, extraordinary material detail",
        ],
        "act4": [
            "Dramatic low-angle fitness product ad for {product_name}: product from below on outdoor dawn training ground, bold saturated neon colors, sharp contrasts, product form dynamic and powerful",
            "Power fitness commercial for {product_name}: ultra-low angle with electric-blue backlight, product silhouette rising with force, high-contrast energetic editorial look",
            "Cinematic fitness power shot for {product_name}: low angle with warm orange and cool neon blue tones, product dominating foreground, bold dynamic shadow, unmistakably the performance hero",
        ],
        "act5": [
            "Emotional fitness product finale for {product_name}: product naturally placed as the hero in golden morning gym light, product leaving a lasting motivational impression, ethereal dust particles, warm aspirational rays",
            "Iconic fitness farewell for {product_name}: product resting in soft morning gym light, warm aspirational glow, wide composition leaving a lasting motivational impression",
            "Dream fitness finale for {product_name}: product in warm sunrise outdoor training setting, golden ethereal particles, breathtaking wide composition, product as the aspirational performance hero",
        ],
        "emotion": "personal progress",
        "style": "cinematic product commercial masterpiece",
        "search": "fitness tracker smart band heart rate monitor waterproof"
    },
    "health": {
        "act1": [
            "Premium wellness product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean white bathroom counter, soft pastel dawn light through frosted window, geometric calm, slow gentle push-in",
            "Luxury wellness product reveal for {product_name}: product centered on natural marble surface in a bright morning bathroom, warm rose-gold dawn light, botanical elements softly blurred behind, slow elegant push-in",
            "Modern wellness lab showcase starring {product_name}: product as the undisputed hero on clean white acrylic shelf, cool clean studio light, wellness props as soft bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour wellness product showcase for {product_name}: soft golden dawn rays illuminate product as the star on a natural light windowsill, volumetric morning light, slow push-in revealing every premium detail",
            "Morning light wellness showcase for {product_name}: warm sunrise through sheer bedroom curtains illuminating product as the star, soft volumetric rays, slow dreamy orbital sweep",
            "Nature light wellness showcase for {product_name}: warm afternoon rays through botanical greenery catching product as the hero, soft golden rim, slow cinematic sweep",
        ],
        "act3": [
            "Luxury wellness product studio close-up of {product_name}: product as precious wellness artifact on a wooden nature-inspired surface, rich warm jewel tones, soft mystical morning fog, botanical elements in background, painterly composition",
            "Artisan wellness close-up of {product_name}: product on smooth stone beside dried botanicals, warm amber and sage jewel tones, morning mist, extreme macro on premium packaging",
            "Wellness noir still-life of {product_name}: product in soft spotlight on dark natural surface, warm amber and deep green tones, mystical mist, extraordinary detail",
        ],
        "act4": [
            "Dramatic wellness product ad for {product_name}: product on sunlit natural wood table as the hero, warm golden tracking shot, lush green nature background softly blurred, shallow depth of field, product silhouette powerfully present",
            "Bold wellness commercial for {product_name}: low-angle with warm sunrise backlight, product silhouette rising calmly against nature bokeh, clean confident editorial look",
            "Cinematic wellness power shot for {product_name}: low angle with warm golden and cool morning green tones, product dominating foreground, bold confident shadow geometry",
        ],
        "act5": [
            "Emotional wellness product finale for {product_name}: product naturally placed as the hero in golden morning setting, product leaving a lasting impression, ethereal light particles, warm nostalgic rays through bedroom window",
            "Iconic wellness farewell for {product_name}: product resting in soft morning botanical light, warm aspirational glow, wide composition leaving a lasting wellness impression",
            "Dream wellness finale for {product_name}: product in golden garden-window setting, floating botanical particles, breathtaking wide composition, product as the beloved wellness hero",
        ],
        "emotion": "mindful morning",
        "style": "cinematic product commercial masterpiece",
        "search": "health fitness tracker sleep monitor step counter"
    },
    "travel": {
        "act1": [
            "Premium travel product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark terminal floor, geometric light patterns from airport windows, pastel accent hues, distant gates softly blurred, slow push-in",
            "Luxury travel product reveal for {product_name}: product centered on polished airport lounge table, warm premium-lounge lighting, runway views softly blurred behind, slow elegant push-in",
            "Adventure travel showcase starring {product_name}: product as the undisputed hero on clean hotel marble floor, geometric ambient light, travel paraphernalia as soft bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour travel product showcase for {product_name}: slow orbital sweep around product as the star, golden rim lighting on premium surfaces, massive airport terminal windows behind, product form clearly revealed",
            "Sunset departure travel showcase for {product_name}: golden sunset rays through terminal panoramic windows illuminate product as the star, volumetric golden light, slow cinematic sweep",
            "Golden lounge travel showcase for {product_name}: warm golden-hour lounge light catching product as the hero on a premium surface, slow orbital sweep revealing premium travel form",
        ],
        "act3": [
            "Luxury travel product artistry close-up of {product_name}: product as precious artifact before massive airport panoramic windows, rich jewel-tone light, departures board softly glowing in background, product silhouette powerfully visible",
            "Artisan travel close-up of {product_name}: product on premium hotel marble beside boarding pass, rich warm jewel tones, departures board bokeh, extreme macro on premium materials",
            "Noir travel still-life of {product_name}: product in focused terminal spotlight, deep midnight-blue and gold tones, airport bokeh lights, extraordinary depth of field on premium texture",
        ],
        "act4": [
            "Dramatic low-angle travel product ad for {product_name}: product from below in dramatic terminal corridor light, bold color contrast, saturated warm and cool tones, product form powerfully present",
            "Bold travel commercial for {product_name}: ultra-low angle with cool blue terminal backlight, product silhouette rising confidently, high-contrast aspirational editorial look",
            "Cinematic travel power shot for {product_name}: low angle with warm golden and cool terminal blue tones, product dominating foreground, bold confident hero shadow",
        ],
        "act5": [
            "Emotional travel product finale for {product_name}: product naturally placed by gate window as the hero in golden afternoon light, aircraft and runway in golden blur behind, product leaving lasting impression, emotional lens flare, aspirational composition",
            "Iconic travel farewell for {product_name}: product resting by terminal window with golden runway sunset, warm nostalgic glow, wide breathtaking composition",
            "Dream travel finale for {product_name}: product by gate in golden sunset departure light, ethereal floating particles, breathtaking wide composition leaving an aspirational travel impression",
        ],
        "emotion": "travel excitement",
        "style": "cinematic product commercial masterpiece",
        "search": "carry on luggage spinner suitcase lightweight"
    },
    "book": {
        "act1": [
            "Premium hardcover book product commercial starring {product_name}: symmetric composition with book as the undisputed hero on a dark wooden table, warm spotlight, geometric precision, slow deliberate push-in",
            "Luxury book product reveal for {product_name}: book centered on aged oak writing desk in a premium library, warm amber lamp light, bookshelves softly blurred behind, slow elegant push-in",
            "Modern reader showcase starring {product_name}: book as the undisputed hero on a clean minimalist desk, cool soft studio light, reading nook as soft bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour book product showcase for {product_name}: dramatic warm god rays illuminate book cover as the star, golden rim lighting on binding and pages, slow orbital camera sweep revealing every detail",
            "Library afternoon showcase for {product_name}: warm afternoon library light through tall windows illuminating book as the star, volumetric dust motes, slow orbital camera sweep",
            "Sunset reading showcase for {product_name}: warm sunset rays through window catching book cover as the hero, golden rim on binding and pages, slow cinematic sweep",
        ],
        "act3": [
            "Luxury book product studio close-up of {product_name}: book as precious artifact with rich warm jewel tones, mystical atmospheric dust particles, candle-like golden lamp light, painterly masterpiece",
            "Artisan book close-up of {product_name}: book on aged leather beside a vintage ink well, deep amber and burgundy jewel tones, candlelight flicker, extreme macro on binding and paper texture",
            "Noir book still-life of {product_name}: book in single spotlight on dark library table, rich warm chocolate and gold tones, mystical dust motes, extraordinary cover and paper detail",
        ],
        "act4": [
            "Dramatic book product ad for {product_name}: book with cover facing camera against warm evening light, bold warm tones, product silhouette powerfully present",
            "Bold book commercial for {product_name}: low-angle with warm amber backlight, book silhouette rising confidently, high-contrast warm editorial look",
            "Cinematic book power shot for {product_name}: low angle with warm golden and amber tones, book dominating foreground, bold confident shadow, unmistakably the intellectual hero",
        ],
        "act5": [
            "Emotional book product finale for {product_name}: book naturally placed as the hero in magical reading nook with warm highlight, product leaving lasting impression, ethereal dust particles, warm nostalgic lamp light",
            "Iconic book farewell for {product_name}: book resting in soft evening reading-nook light, warm nostalgic amber glow, wide composition leaving a lasting intellectual impression",
            "Dream book finale for {product_name}: book in warm golden library evening with floating dust particles, breathtaking wide composition, book as the beloved intellectual hero",
        ],
        "emotion": "intellectual discovery",
        "style": "cinematic product commercial masterpiece",
        "search": "book reading lamp clip-on LED desk light"
    },
    "science": {
        "act1": [
            "Premium science product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean lab counter, cool blue-white accent lighting, geometric precision, slow push-in",
            "Luxury science product reveal for {product_name}: product centered on polished glass lab bench in a premium research lab, cool white scientific light, lab instruments softly blurred behind, slow elegant push-in",
            "Modern discovery showcase starring {product_name}: product as the undisputed hero on clean white acrylic shelf, cool LED scientific light, microscopes as soft bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour science product showcase for {product_name}: dramatic god rays through lab window illuminate product as the star, golden rim lighting on premium surfaces, slow orbital camera sweep",
            "Lab spotlight science showcase for {product_name}: single overhead laboratory spotlight illuminating product as the star, volumetric clean-room particles, slow orbital sweep",
            "Discovery science showcase for {product_name}: warm afternoon light through lab window catching product as the hero, cool rim lighting, slow cinematic orbital sweep",
        ],
        "act3": [
            "Luxury science product studio close-up of {product_name}: product as precious scientific artifact, rich cool jewel tones, mystical atmospheric particles, lab bokeh in background, painterly masterpiece",
            "Artisan science close-up of {product_name}: product on polished steel lab surface beside precision instruments, cool electric-blue jewel tones, clean-room particle bokeh, extreme macro",
            "Science noir still-life of {product_name}: product in focused lab spotlight, high-contrast cool blue and silver tones, mystical clean-room haze, extraordinary surface detail",
        ],
        "act4": [
            "Dramatic low-angle science product ad for {product_name}: product from below against laboratory backdrop, bold saturated cool tones, sharp dramatic shadows, product silhouette powerfully present",
            "Bold science commercial for {product_name}: ultra-low angle with cool electric-blue backlight, product silhouette rising with precision, high-contrast scientific editorial look",
            "Cinematic science power shot for {product_name}: low angle with cool steel-blue and warm amber tones, product dominating foreground, bold precise shadow, unmistakably the discovery hero",
        ],
        "act5": [
            "Emotional science product finale for {product_name}: product naturally placed as the hero on a beautiful lab bench, product leaving lasting impression, golden light, ethereal particles",
            "Iconic science farewell for {product_name}: product resting on lit lab surface, warm aspirational glow, wide composition leaving a lasting discovery impression",
            "Dream science finale for {product_name}: product in golden laboratory evening light with floating clean-room particles, breathtaking wide composition, product as the breakthrough hero",
        ],
        "emotion": "scientific discovery",
        "style": "cinematic product commercial masterpiece",
        "search": "digital microscope science kit laboratory"
    },
    "self-improvement": {
        "act1": [
            "Premium self-improvement product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean desk, warm morning spotlight, geometric precision, slow deliberate push-in",
            "Luxury self-improvement product reveal for {product_name}: product centered on elegant walnut writing desk in a bright morning study, warm amber lamp light, books softly blurred behind, slow elegant push-in",
            "Modern productivity showcase starring {product_name}: product as the undisputed hero on a clean minimalist desk, warm soft morning light, organized desk accessories as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour self-improvement product showcase for {product_name}: dramatic warm god rays illuminate product as the star, golden rim lighting on premium surfaces, slow orbital sweep",
            "Morning motivation showcase for {product_name}: warm sunrise light through study window illuminating product as the star, volumetric morning rays, slow orbital sweep",
            "Productivity golden light showcase for {product_name}: warm afternoon desk-lamp catching product as the hero, soft golden rim, slow cinematic sweep",
        ],
        "act3": [
            "Luxury self-improvement product studio close-up of {product_name}: product as precious artifact on wooden desk, rich warm jewel tones, mystical atmospheric dust particles, candle-like morning light, painterly masterpiece",
            "Artisan planner close-up of {product_name}: product on aged oak desk beside a fountain pen, deep warm amber jewel tones, morning mist particles, extreme macro on cover and paper texture",
            "Noir planner still-life of {product_name}: product in focused study spotlight, rich warm chocolate and gold tones, mystical dust motes, extraordinary cover detail",
        ],
        "act4": [
            "Dramatic self-improvement product ad for {product_name}: product against bright morning window, bold warm tones, product silhouette powerfully present",
            "Bold productivity commercial for {product_name}: low-angle with warm golden backlight, product silhouette rising with purpose, high-contrast motivational editorial look",
            "Cinematic productivity power shot for {product_name}: low angle with warm amber morning tones, product dominating foreground, bold confident shadow, unmistakably the growth hero",
        ],
        "act5": [
            "Emotional self-improvement product finale for {product_name}: product naturally placed as the hero on a beautiful organized desk, product leaving lasting impression, ethereal golden morning light",
            "Iconic self-improvement farewell for {product_name}: product resting in soft morning desk light, warm aspirational glow, wide composition leaving a lasting growth impression",
            "Dream productivity finale for {product_name}: product in golden study morning with floating dust particles, breathtaking wide composition, product as the aspirational growth hero",
        ],
        "emotion": "personal transformation",
        "style": "cinematic product commercial masterpiece",
        "search": "daily planner journal self improvement notebook"
    },
    "blockchain": {
        "act1": [
            "Premium crypto product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark desk, cool blue neon accent, geometric precision, glowing crypto charts on monitor softly blurred behind, slow dramatic push-in",
            "Luxury crypto product reveal for {product_name}: product centered on dark carbon-fiber surface in a premium trading setup, cool electric-blue neon light, trading screens softly blurred behind, slow elegant push-in",
            "Modern crypto showcase starring {product_name}: product as the undisputed hero on sleek dark glass desk, vivid neon-blue accent light, crypto charts as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour crypto product showcase for {product_name}: slow orbital sweep around product as the star, cool blue rim lighting, multi-monitor trading setup glowing in background, every premium button and surface revealed",
            "Neon crypto product showcase for {product_name}: vivid neon-blue and purple light catching product as the hero on dark surface, volumetric haze, slow orbital sweep revealing every hardware detail",
            "Trading desk crypto showcase for {product_name}: cool electric-blue overhead light illuminating product as the star, crypto monitor bokeh behind, slow cinematic sweep",
        ],
        "act3": [
            "Luxury crypto product close-up of {product_name}: product as powerful arcane artifact, rich cool jewel tones, mystical blue atmospheric particles, holographic blockchain visualization in background, product silhouette unmistakably present",
            "Artisan crypto close-up of {product_name}: product on dark carbon surface beside hardware components, deep electric-blue and cyan jewel tones, holographic bokeh, extreme macro on hardware details",
            "Noir crypto still-life of {product_name}: product in focused neon spotlight on dark surface, high-contrast electric-blue and deep black tones, mystical haze, extraordinary hardware detail",
        ],
        "act4": [
            "Dramatic low-angle crypto product ad for {product_name}: product from below against neon-lit multi-monitor background, bold saturated cool tones, sharp contrasts, product form powerfully present",
            "Bold crypto commercial for {product_name}: ultra-low angle with electric-blue neon backlight, product silhouette towering powerfully, high-contrast futuristic editorial look",
            "Cinematic crypto power shot for {product_name}: low angle with vivid neon blue and deep black, product dominating foreground, bold confident shadow, unmistakably the crypto security hero",
        ],
        "act5": [
            "Emotional crypto product finale for {product_name}: product naturally placed as the hero in spectacular multi-monitor setup, product leaving lasting impression, glowing charts and crypto data, vibrant neon and deep blue tones",
            "Iconic crypto farewell for {product_name}: product resting in soft neon-blue evening trading setup, atmospheric glow, wide breathtaking composition",
            "Dream crypto finale for {product_name}: product in vibrant neon trading desk evening with floating holographic particles, breathtaking wide composition, product as the digital security hero",
        ],
        "emotion": "crypto confidence",
        "style": "cinematic product commercial masterpiece",
        "search": "hardware wallet crypto ledger trezor"
    },
    "it-tech": {
        "act1": [
            "Premium tech product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean premium desk setup, RGB accent lighting in geometric pattern, keyboard and monitor softly blurred behind, slow revealing push-in",
            "Luxury tech product reveal for {product_name}: product centered on premium brushed aluminum desk in a sleek battlestation, RGB accent lighting, gaming peripherals softly blurred behind, slow elegant push-in",
            "Modern battlestation showcase starring {product_name}: product as the undisputed hero on clean glass desk, vivid RGB accent light, dual monitors as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour tech product showcase for {product_name}: slow orbital sweep around product on a premium battlestation desk, golden rim lighting and RGB reflections on product surfaces, hyper-detailed textures catching spectacular light",
            "RGB tech product showcase for {product_name}: vivid RGB wash catching product as the hero on premium desk surface, volumetric haze, slow orbital sweep revealing every premium tech detail",
            "Battlestation tech showcase for {product_name}: overhead warm-white and RGB accent catching product as the star, slow cinematic sweep revealing form and texture",
        ],
        "act3": [
            "Luxury tech product close-up of {product_name}: product as precious high-tech artifact on clean white desk with dramatic RGB backdrop, rich RGB jewel tones, dramatic atmospheric particles, product silhouette powerfully in every frame",
            "Artisan tech close-up of {product_name}: product on premium aluminum surface beside mechanical keys, deep RGB jewel tones, atmospheric haze, extreme macro on premium tech surface",
            "Noir tech still-life of {product_name}: product in focused studio spotlight on dark surface, high-contrast RGB and deep black tones, atmospheric haze, extraordinary tech detail",
        ],
        "act4": [
            "Dramatic low-angle tech product ad for {product_name}: product from below against RGB-lit setup, bold saturated colors, sharp contrasts, product form powerfully present",
            "Bold tech commercial for {product_name}: ultra-low angle with vivid RGB backlight, product silhouette rising powerfully, high-contrast futuristic editorial look",
            "Cinematic tech power shot for {product_name}: low angle with vivid RGB and cool tech blue, product dominating foreground, bold confident shadow, unmistakably the performance tech hero",
        ],
        "act5": [
            "Emotional tech product finale for {product_name}: product naturally placed as the hero in complete premium battlestation, product leaving lasting impression, spectacular RGB light, vibrant neon tones",
            "Iconic tech farewell for {product_name}: product resting in soft RGB evening battlestation, atmospheric glow, wide breathtaking composition",
            "Dream tech finale for {product_name}: product in vibrant RGB battlestation evening with floating atmospheric particles, breathtaking wide composition, product as the premium performance hero",
        ],
        "emotion": "tech satisfaction",
        "style": "cinematic product commercial masterpiece",
        "search": "mechanical keyboard rgb gaming setup"
    },
    "tech": {
        "act1": [
            "Premium tech product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean premium desk setup, RGB accent lighting in geometric pattern, monitor and accessories softly blurred behind, slow revealing push-in",
            "Luxury tech product reveal for {product_name}: product centered on premium white desk in a sleek modern workspace, cool LED accent lighting, tech accessories softly blurred behind, slow elegant push-in",
            "Modern workspace showcase starring {product_name}: product as the undisputed hero on clean glass desk, warm cool-white accent light, monitors as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour tech product showcase for {product_name}: slow orbital sweep around product on a premium tech desk, golden rim lighting and RGB reflections on product surfaces, hyper-detailed textures catching spectacular light",
            "Warm tech product showcase for {product_name}: warm afternoon window light catching product as the hero on premium desk, volumetric rays, slow orbital sweep",
            "Studio tech showcase for {product_name}: cool overhead LED catching product as the star, RGB accent bokeh behind, slow cinematic sweep revealing premium form",
        ],
        "act3": [
            "Luxury tech product close-up of {product_name}: product as precious high-tech artifact, rich RGB jewel tones, dramatic atmospheric particles, product silhouette powerfully in every frame",
            "Artisan tech close-up of {product_name}: product on clean white surface with cool LED rim, deep cool-white and RGB jewel tones, atmospheric haze, extreme macro on premium tech detail",
            "Noir tech still-life of {product_name}: product in focused desk spotlight, cool white and deep shadow tones, atmospheric haze, extraordinary surface detail",
        ],
        "act4": [
            "Dramatic low-angle tech product ad for {product_name}: product from below against RGB-lit ceiling, bold saturated colors, sharp contrasts, product form powerfully present",
            "Bold tech commercial for {product_name}: ultra-low angle with cool white and RGB backlight, product silhouette rising powerfully, high-contrast editorial look",
            "Cinematic tech power shot for {product_name}: low angle with cool white and vivid RGB, product dominating foreground, bold confident shadow, unmistakably the modern tech hero",
        ],
        "act5": [
            "Emotional tech product finale for {product_name}: product naturally placed as the hero in complete premium battlestation, product leaving lasting impression, spectacular RGB light, vibrant neon tones",
            "Iconic tech farewell for {product_name}: product resting in soft warm evening workspace, atmospheric glow, wide breathtaking composition",
            "Dream tech finale for {product_name}: product in warm premium workspace evening with floating atmospheric particles, breathtaking wide composition, product as the modern tech hero",
        ],
        "emotion": "tech satisfaction",
        "style": "cinematic product commercial masterpiece",
        "search": "mechanical keyboard rgb gaming setup"
    },
    "economy": {
        "act1": [
            "Premium finance product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean office desk, warm spotlight, geometric precision, financial documents and planner softly blurred behind, slow push-in",
            "Luxury finance product reveal for {product_name}: product centered on mahogany executive desk in a premium office, warm amber desk lamp light, financial charts softly blurred behind, slow elegant push-in",
            "Modern finance showcase starring {product_name}: product as the undisputed hero on clean glass desk, cool professional office light, spreadsheets as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour finance product showcase for {product_name}: dramatic warm god rays through office window illuminate product as the star, golden rim lighting on premium surfaces, slow orbital sweep",
            "Morning office finance showcase for {product_name}: warm sunrise through office window illuminating product as the star, volumetric golden rays, slow orbital sweep",
            "Professional office showcase for {product_name}: warm desk lamp catching product as the hero, financial bokeh behind, slow cinematic sweep",
        ],
        "act3": [
            "Luxury finance product close-up of {product_name}: product as precious professional artifact on a mahogany desk, rich warm jewel tones, mystical atmospheric particles, candle-like golden office light, painterly masterpiece",
            "Artisan finance close-up of {product_name}: product on aged mahogany beside a premium pen set, deep warm amber and gold jewel tones, office atmospheric haze, extreme macro on premium cover",
            "Noir finance still-life of {product_name}: product in focused office spotlight, rich warm gold and deep brown tones, mystical office atmosphere, extraordinary premium detail",
        ],
        "act4": [
            "Dramatic low-angle finance product ad for {product_name}: product from below against morning office window light, bold saturated warm tones, product silhouette powerfully present",
            "Bold finance commercial for {product_name}: low-angle with warm amber office backlight, product silhouette rising confidently, high-contrast professional editorial look",
            "Cinematic finance power shot for {product_name}: low angle with warm golden and deep office tones, product dominating foreground, bold confident professional shadow",
        ],
        "act5": [
            "Emotional finance product finale for {product_name}: product naturally placed as the hero in complete premium office desk setup, product leaving lasting impression, golden morning office light, fluid camera movement",
            "Iconic finance farewell for {product_name}: product resting in soft executive office morning light, warm professional glow, wide composition leaving a lasting financial impression",
            "Dream finance finale for {product_name}: product in warm golden executive office with floating atmospheric particles, breathtaking wide composition, product as the financial success hero",
        ],
        "emotion": "financial control",
        "style": "cinematic product commercial masterpiece",
        "search": "budget planner financial notebook organizer"
    },
    "finance": {
        "act1": [
            "Premium finance product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean office desk, warm spotlight, geometric precision, financial charts and documents softly blurred behind, slow push-in",
            "Luxury finance product reveal for {product_name}: product centered on polished marble desk in a premium financial office, warm amber accent light, financial data softly blurred behind, slow elegant push-in",
            "Modern finance showcase starring {product_name}: product as the undisputed hero on clean executive glass desk, cool professional light, financial charts as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour finance product showcase for {product_name}: dramatic warm god rays through office window illuminate product as the star, golden rim lighting on premium surfaces, slow orbital sweep",
            "Morning finance showcase for {product_name}: warm sunrise through tall office windows illuminating product as the star, volumetric golden rays, slow orbital sweep",
            "Executive office showcase for {product_name}: warm overhead office light catching product as the hero, financial chart bokeh behind, slow cinematic sweep",
        ],
        "act3": [
            "Luxury finance product close-up of {product_name}: product as precious professional artifact on a mahogany desk, rich warm jewel tones, mystical atmospheric particles, candle-like golden office light, painterly masterpiece",
            "Artisan finance close-up of {product_name}: product on polished oak beside a gold fountain pen, deep warm amber and gold jewel tones, atmospheric haze, extreme macro on premium surface",
            "Noir finance still-life of {product_name}: product in executive spotlight, rich warm gold and deep walnut tones, mystical haze, extraordinary premium detail",
        ],
        "act4": [
            "Dramatic low-angle finance product ad for {product_name}: product from below against morning office window light, bold saturated warm tones, product silhouette powerfully present",
            "Bold finance commercial for {product_name}: low-angle with warm golden office backlight, product silhouette rising with authority, high-contrast professional editorial look",
            "Cinematic finance power shot for {product_name}: low angle with warm golden and deep office tones, product dominating foreground, bold confident authority shadow",
        ],
        "act5": [
            "Emotional finance product finale for {product_name}: product naturally placed as the hero in complete premium office desk setup, product leaving lasting impression, golden morning office light, fluid camera movement",
            "Iconic finance farewell for {product_name}: product resting in soft morning executive office light, warm professional glow, wide composition leaving a lasting finance impression",
            "Dream finance finale for {product_name}: product in warm golden executive office with floating atmospheric particles, breathtaking wide composition, product as the premium financial hero",
        ],
        "emotion": "financial control",
        "style": "cinematic product commercial masterpiece",
        "search": "budget planner financial notebook organizer"
    },
    "living": {
        "act1": [
            "Premium home product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a premium living room shelf, soft spotlight, pastel accent hues, cozy home interior softly blurred behind, slow push-in",
            "Luxury home product reveal for {product_name}: product centered on floating white shelf in a premium Scandinavian living room, warm afternoon light, lifestyle decor softly blurred behind, slow elegant push-in",
            "Modern home showcase starring {product_name}: product as the undisputed hero on styled console table, warm ambient living-room light, cozy interior as bokeh backdrop, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour home product showcase for {product_name}: dramatic god rays through living room window illuminate product as the star, golden rim lighting, slow orbital sweep revealing premium details",
            "Afternoon home showcase for {product_name}: warm afternoon window light catching product as the hero on living room shelf, volumetric golden rays, slow orbital sweep",
            "Cozy home showcase for {product_name}: warm table lamp catching product as the star on a styled shelf, home interior bokeh behind, slow cinematic sweep",
        ],
        "act3": [
            "Luxury home product close-up of {product_name}: product as precious artifact on a styled home shelf, rich jewel-tone color grading, mystical atmospheric particles, warm home interior backdrop, painterly masterpiece",
            "Artisan home close-up of {product_name}: product on natural linen beside dried botanicals, warm amber and sage jewel tones, cozy home atmosphere, extreme macro on premium home texture",
            "Noir home still-life of {product_name}: product in focused living room spotlight, deep warm amber and cream tones, mystical dust motes, extraordinary home product detail",
        ],
        "act4": [
            "Dramatic low-angle home product ad for {product_name}: product from below, cozy living room golden light behind, bold saturated colors, sharp contrasts, product silhouette powerfully present",
            "Bold home commercial for {product_name}: low-angle with warm amber living room backlight, product silhouette rising comfortably, high-contrast home editorial look",
            "Cinematic home power shot for {product_name}: low angle with warm golden and soft ambient tones, product dominating foreground, bold confident shadow, unmistakably the lifestyle hero",
        ],
        "act5": [
            "Emotional home product finale for {product_name}: product naturally placed as the hero on a beautifully styled shelf in golden living space, product leaving lasting impression, ethereal particles, breathtaking composition",
            "Iconic home farewell for {product_name}: product resting in soft golden evening living room light, warm nostalgic glow, wide composition leaving a lasting home impression",
            "Dream home finale for {product_name}: product in warm golden living room with floating atmospheric particles, breathtaking wide composition, product as the beloved lifestyle hero",
        ],
        "emotion": "home comfort",
        "style": "cinematic product commercial masterpiece",
        "search": "living home decor lifestyle product"
    },
    "default": {
        "act1": [
            "Premium product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark surface, single warm spotlight, geometric precision, pastel accent hues, slow push-in",
            "Luxury product reveal for {product_name}: product centered on polished dark surface, warm premium spotlight, minimalist props softly blurred behind, slow elegant push-in",
            "Modern product showcase starring {product_name}: product as the undisputed hero on clean dark platform, cool-warm accent light, aspirational backdrop as bokeh, deliberate slow reveal",
        ],
        "act2": [
            "Golden-hour product showcase for {product_name}: dramatic volumetric light beams illuminate product as the star, golden rim lighting on every surface, slow orbital camera sweep",
            "Warm product showcase for {product_name}: warm golden spotlight from above illuminating product as the hero, volumetric rays, slow orbital sweep revealing every premium surface",
            "Studio product showcase for {product_name}: single overhead beauty light catching product as the star, atmospheric haze, slow cinematic sweep",
        ],
        "act3": [
            "Luxury product studio close-up of {product_name}: product as a precious artifact on dark velvet, rich jewel-tone color grading, mystical atmospheric fog and particles",
            "Artisan product close-up of {product_name}: product on dark reflective surface, deep jewel-tone light, atmospheric smoke, extreme macro on premium surface texture",
            "Noir product still-life of {product_name}: product in focused spotlight on dark surface, high-contrast jewel tones, mystical fog, extraordinary product detail",
        ],
        "act4": [
            "Dramatic low-angle product ad for {product_name}: product from below against dramatic light, bold saturated colors, sharp contrasts, product silhouette powerfully present",
            "Bold product commercial for {product_name}: ultra-low angle with dramatic backlight, product silhouette towering powerfully, high-contrast premium editorial look",
            "Cinematic product power shot for {product_name}: low angle with bold warm and cool accent tones, product dominating foreground, confident shadow, unmistakably the hero",
        ],
        "act5": [
            "Emotional product finale for {product_name}: product naturally placed as the hero in impossibly beautiful aspirational setting, ethereal golden particles, breathtaking wide composition",
            "Iconic product farewell for {product_name}: product resting in warm golden aspirational setting, atmospheric glow, wide breathtaking composition",
            "Dream product finale for {product_name}: product in warm golden atmospheric setting with floating ethereal particles, breathtaking wide composition, product as the beloved aspirational hero",
        ],
        "emotion": "everyday life",
        "style": "cinematic product commercial masterpiece",
        "search": ""
    }
}

_log_buffer = []
_telegram_sent = False


def log(msg: str) -> None:
    print(msg)
    _log_buffer.append(msg)


def send_telegram(message: str, success: bool = True, credits: dict = None, topic_info: dict = None) -> None:
    global _telegram_sent
    if _telegram_sent:
        log("[TELEGRAM] Already sent, skipping")
        return
    if not Config.TELEGRAM_BOT_TOKEN or not Config.TELEGRAM_CHAT_ID:
        return
    try:
        if topic_info:
            expected = topic_info.get("expected", "")
            actual = topic_info.get("actual", "")
            matched = topic_info.get("matched", False)
            if matched:
                message = f"✅ 주제 일치: {actual}\n\n" + message
            else:
                message = f"⚠️ 주제 불일치!\n요청: {expected}\n실제: {actual}\n\n" + message

        if credits:
            message += f"\n\n💳 크레딧: {' | '.join([f'{k}: {v}' for k, v in credits.items()])}"

        important = [
            l for l in _log_buffer if "Poll" not in l and "dreaming" not in l and "waiting" not in l.lower()]
        log_text = chr(10).join(important[-25:])[:2500]
        log_text = log_text.replace("&", "&amp;").replace(
            "<", "&lt;").replace(">", "&gt;")
        message += f"\n\n📋 로그:\n<code>{log_text}</code>"

        full_msg = f"{'✅' if success else '❌'} [Shorts]\n\n{message}"
        if len(full_msg) > 4096:
            full_msg = full_msg[:4080] + "...</code>"

        r = requests.post(
            f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": Config.TELEGRAM_CHAT_ID,
                  "text": full_msg, "parse_mode": "HTML"},
            timeout=15
        )
        if r.status_code == 200:
            _telegram_sent = True
            log("[TELEGRAM] ✓ Sent")
    except Exception as e:
        log(f"[TELEGRAM] Error: {e}")


def check_luma_credits() -> Optional[float]:
    if not Config.LUMA_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.lumalabs.ai/dream-machine/v1/credits",
            headers={"Authorization": f"Bearer {Config.LUMA_API_KEY}"},
            timeout=10
        )
        if r.status_code == 200:
            b = r.json().get("credit_balance", r.json().get("credits"))
            if b:
                log(f"[CREDITS] Luma: {b:.2f}")
                return float(b)
    except:
        pass
    return None


def check_stability_credits() -> Optional[float]:
    if not Config.STABILITY_API_KEY:
        return None
    try:
        r = requests.get(
            "https://api.stability.ai/v1/user/balance",
            headers={"Authorization": f"Bearer {Config.STABILITY_API_KEY}"},
            timeout=10
        )
        if r.status_code == 200:
            b = r.json().get("credits")
            if b:
                log(f"[CREDITS] Stability: {b:.2f}")
                return float(b)
    except:
        pass
    return None


def check_all_credits() -> dict:
    c = {}
    l = check_luma_credits()
    if l:
        c["luma"] = round(l, 2)
    s = check_stability_credits()
    if s:
        c["stability"] = round(s, 2)
    return c


class AffiliateLinkGenerator:
    @staticmethod
    def generate_coupang_link(kw: str) -> str:
        enc = urllib.parse.quote(kw)
        if not all([Config.COUPANG_ACCESS_KEY, Config.COUPANG_SECRET_KEY, Config.COUPANG_PARTNER_ID]):
            return f"https://www.coupang.com/np/search?q={enc}"
        try:
            m, p = "POST", "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
            dt = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            sig = hmac.new(Config.COUPANG_SECRET_KEY.encode(),
                           (dt + m + p).encode(), hashlib.sha256).hexdigest()
            r = requests.post(
                f"https://api-gateway.coupang.com{p}",
                json={"coupangUrls": [
                    f"https://www.coupang.com/np/search?q={enc}"]},
                headers={
                    "Authorization": f"CEA algorithm=HmacSHA256, access-key={Config.COUPANG_ACCESS_KEY}, signed-date={dt}, signature={sig}"},
                timeout=10
            )
            if r.status_code == 200 and r.json().get("data"):
                return r.json()["data"][0].get("shortenUrl", f"https://www.coupang.com/np/search?q={enc}")
        except:
            pass
        return f"https://www.coupang.com/np/search?q={enc}"

    @staticmethod
    def generate_amazon_link(kw: str) -> str:
        enc = urllib.parse.quote(kw)
        tag = Config.AMAZON_PA_PARTNER_TAG
        if tag:
            return f"https://www.amazon.com/s?k={enc}&tag={tag}"
        return f"https://www.amazon.com/s?k={enc}"

    @classmethod
    def generate_all(cls, kw: str) -> Dict[str, str]:
        return {
            "coupang": cls.generate_coupang_link(kw),
            "amazon": cls.generate_amazon_link(kw)
        }


def download_video(url: str, path: str, svc: str) -> bool:
    try:
        r = requests.get(url, timeout=300, stream=True)
        r.raise_for_status()
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        size = Path(path).stat().st_size
        log(f"[{svc}] Downloaded {size / 1024 / 1024:.2f} MB")
        return size > 50000
    except Exception as e:
        log(f"[{svc}] Download error: {e}")
        return False


def save_video_direct(data: bytes, path: str, svc: str) -> bool:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        size = len(data)
        log(f"[{svc}] Saved {size / 1024 / 1024:.2f} MB")
        return size > 50000
    except Exception as e:
        log(f"[{svc}] Save error: {e}")
        return False


def get_story_template(topic: str, override: dict = None, product_name: str = "", day_seed: int = None) -> dict:
    if override:
        return override

    tk = topic.lower().replace(" ", "-").replace("_", "-")
    if tk in STORY_TEMPLATES:
        template = STORY_TEMPLATES[tk]
    else:
        template = None
        for key in STORY_TEMPLATES:
            if key in tk or tk in key:
                template = STORY_TEMPLATES[key]
                break
        if template is None:
            template = STORY_TEMPLATES["default"]

    # When an act value is a list, pick one entry deterministically by day
    if day_seed is None:
        day_seed = _day_of_year()
    rng = random.Random(day_seed)

    if not product_name:
        result = {}
        for k, v in template.items():
            if isinstance(v, list):
                result[k] = rng.choice(v)
            else:
                result[k] = v
        return result

    # Substitute {product_name} placeholders with the actual product name
    safe_pname = product_name.replace("{", "(").replace("}", ")")
    result = {}
    for k, v in template.items():
        if isinstance(v, list):
            chosen = rng.choice(v)
            result[k] = chosen.replace("{product_name}", safe_pname)
        elif isinstance(v, str):
            result[k] = v.replace("{product_name}", safe_pname)
        else:
            result[k] = v
    # If search is empty or not set, fall back to safe_pname as the search query
    if not result.get("search"):
        result["search"] = safe_pname
    return result


# Category-to-physical-form mapping so AI image generators understand what to draw
PRODUCT_FORM_HINTS = {
    "book": "a hardcover book with visible cover art",
    "health": "a wellness product bottle or package on display",
    "fitness": "a sleek fitness device or tracker",
    "coffee": "a coffee bag or brewing equipment",
    "k-beauty": "skincare bottles in elegant packaging",
    "k-cafe": "a premium coffee cup or cafe product",
    "tech": "a modern electronic device with subtle LED indicators",
    "fashion": "a premium fashion accessory",
    "travel": "a quality travel bag or luggage",
    "music": "premium headphones or audio equipment",
    "movie": "a home theater device or media player",
    "blockchain": "a hardware wallet device with a small screen",
    "economy": "a premium planner or financial notebook",
    "finance": "a premium planner or financial notebook",
    "living": "a stylish home decor item or organizer",
    "science": "a digital microscope or science experiment kit on display",
    "self-improvement": "a premium hardcover planner or self-help journal",
    "philosophy": "a premium leather-bound journal or philosophy hardcover book",
    "history": "a premium hardcover historical atlas or history book",
    "psychology": "a mindfulness journal or wellness notebook",
    "education": "a premium educational textbook or learning kit",
    "bestseller": "a hardcover book with visible cover art",
    "default": "the featured product",
}


def _get_form_hint(name: str) -> str:
    """Return a physical-form hint for the product based on keywords in its name."""
    name_lower = name.lower()
    for keyword, hint in PRODUCT_FORM_HINTS.items():
        if keyword != "default" and keyword in name_lower:
            return hint
    return PRODUCT_FORM_HINTS["default"]


# All available cinematic director styles (must match keys in director_styles inside build_act_prompt)
_ALL_DIRECTOR_STYLES = [
    "setup", "action", "reveal", "dramatic", "payoff",
    "neon_noir", "macro_detail", "aerial_sweep", "film_noir", "pastel_dream",
]


def _day_of_year() -> int:
    """Return the current day-of-year (1–366) for deterministic daily seeding."""
    return datetime.now().timetuple().tm_yday


def _get_style_rotation(day_seed: int = None) -> list:
    """Return a day-seeded shuffle of 5 director styles for the 5 acts.

    Using the day-of-year as the seed means every video on the same calendar
    day uses the same style combination (deterministic), while each new day
    brings a fresh ordering for variety.
    """
    if day_seed is None:
        day_seed = _day_of_year()
    rng = random.Random(day_seed)
    styles = list(_ALL_DIRECTOR_STYLES)
    rng.shuffle(styles)
    return styles[:5]


def build_act_prompt(act_desc: str, act_focus: str, name: str, visual: str, style: str) -> str:
    """Ultra-cinematic product CF prompts — product is always the undisputed star"""

    # Strip shot-type prefixes like "MACRO: ", "TRACKING: ", "CLOSE-UP: ", etc.
    # Require at least 2 uppercase letters to avoid matching single-letter abbreviations.
    clean_desc = re.sub(r'^[A-Z]{2,}[A-Z\s\-]*:\s*', '', act_desc.strip())

    # Each act uses a clearly distinct visual style to maximize variety.
    # These describe CINEMATIC TECHNIQUES for a product commercial, not just director names.
    director_styles = {
        "setup": (
            "product commercial: symmetric composition with product as the undisputed star at center, "
            "pastel color palette, clean bright studio, soft diffused window light, "
            "warm accent highlight from the side, "
            "slow deliberate camera push-in"
        ),
        "action": (
            "product commercial: outdoor golden-hour setting with product as the clear hero, "
            "dramatic warm god rays illuminating the product from behind, "
            "product form catching reflected golden light, rich warm amber tones, "
            "slow-motion orbital camera sweep around the product"
        ),
        "reveal": (
            "product commercial: dark moody still-life studio with product as a precious jewel, "
            "deep shadows with a single focused spotlight on the product as the star, "
            "jewel-tone color grading making product surfaces glow, "
            "mystical atmospheric smoke and particles, extreme shallow depth of field, "
            "anamorphic lens flare, every frame a museum painting of the product"
        ),
        "dramatic": (
            "product commercial: low-angle shot with product dominating the foreground as the hero, "
            "bold saturated colors, cool blue ambient light with strong orange rim backlight "
            "dramatically silhouetting the product, sharp dramatic shadows, "
            "fluid tracking shot at ground level, product silhouette powerfully present"
        ),
        "payoff": (
            "product commercial: dreamy open-sky sunset landscape with product as the beloved final hero, "
            "ethereal floating light particles surrounding the product, "
            "warm emotional backlighting making product glow, "
            "breathtaking wide composition, "
            "magazine-cover perfection"
        ),
        "neon_noir": (
            "product commercial: cyberpunk city night setting with product as the glowing centerpiece, "
            "vivid neon magenta and cyan rim lights cutting sharp shadows across the product, "
            "rain-slicked reflective surface beneath, ultra-saturated color grading, "
            "slow low-angle tracking shot with cinematic depth"
        ),
        "macro_detail": (
            "product commercial: extreme close-up studio macro shot with product as the precious subject, "
            "razor-sharp focus on premium material textures and surface craftsmanship, "
            "silky bokeh background with soft studio fill light, "
            "slow creeping push-in revealing every exquisite detail"
        ),
        "aerial_sweep": (
            "product commercial: bird's-eye overhead flat-lay with product as the immaculate hero, "
            "tilt-shift miniature effect softening edges, clean neutral surface, "
            "symmetrical arrangement of complementary props, "
            "gentle clockwise rotation for a premium editorial feel"
        ),
        "film_noir": (
            "product commercial: classic film noir monochrome studio with product as the mysterious star, "
            "high-contrast venetian blind shadow stripes across the product surface, "
            "single hard sidelight carving dramatic form, "
            "deep blacks and brilliant highlights, moody atmospheric smoke"
        ),
        "pastel_dream": (
            "product commercial: soft pastel dreamscape with product as the ethereal centerpiece, "
            "delicate rose and lavender gradients, gossamer soft-focus haze, "
            "floating light orbs and gentle bokeh, "
            "slow dreamy drift creating a romantic fairy-tale atmosphere"
        ),
    }

    director_style = director_styles.get(act_focus, director_styles["setup"])

    # Truncate name to avoid oversized prompts; strip trailing punctuation for clean joins
    safe_name = name[:60].strip().rstrip(". ") if name else "product"

    # Physical form hint so the AI knows what kind of object to render
    form_hint = _get_form_hint(safe_name)

    # Per-act product visibility — the product is the unmistakable star of the CF
    product_visibility = {
        "setup": (
            f"{form_hint} as the hero centered in the commercial frame, "
            f"clean elegant product silhouette with warm accent light, "
            f"inviting the viewer to look closer"
        ),
        "action": (
            f"{form_hint} as the star of the scene — positioned mid-frame "
            f"with a golden spotlight creating a beautiful glow around it, "
            f"product shape clearly catching reflected light"
        ),
        "reveal": (
            f"{form_hint} as the precious centerpiece of this luxury still-life — "
            f"close detail shot showing premium material textures and craftsmanship, "
            f"elegant product form as the undisputed focus"
        ),
        "dramatic": (
            f"{form_hint} dominating the low-angle frame as the hero, "
            f"product silhouette powerfully backlit, "
            f"an unmistakable focal point radiating confidence"
        ),
        "payoff": (
            f"{form_hint} as the beloved hero of the finale — "
            f"naturally settled in the scene with a warm highlight, "
            f"leaving a lasting and unforgettable impression"
        ),
        "neon_noir": (
            f"{form_hint} glowing as the cyberpunk hero of the frame, "
            f"neon rim light tracing its silhouette with vivid colour, "
            f"product surfaces reflecting wet street light below"
        ),
        "macro_detail": (
            f"{form_hint} filling the frame in extreme close-up as the sole subject, "
            f"every surface texture and material detail exquisitely rendered, "
            f"background dissolved into silky bokeh"
        ),
        "aerial_sweep": (
            f"{form_hint} perfectly centred in the overhead flat-lay composition, "
            f"product form and proportions clearly displayed from above, "
            f"symmetrical styling reinforcing the premium hero status"
        ),
        "film_noir": (
            f"{form_hint} sculpted by hard sidelight as the noir hero, "
            f"dramatic shadow stripes accentuating product form and edges, "
            f"high-contrast monochrome revealing premium craftsmanship"
        ),
        "pastel_dream": (
            f"{form_hint} resting softly as the dreamy centerpiece, "
            f"gentle pastel light caressing its surfaces, "
            f"product form glowing warmly in the ethereal haze"
        ),
    }
    visibility = product_visibility.get(
        act_focus,
        f"{form_hint} as the undisputed star of the commercial frame, accent light"
    )

    # Scene description and director style come FIRST so the atmosphere is established
    # even if the prompt is truncated; product visibility is added last to complement
    parts = [
        clean_desc.rstrip(". "),
        director_style.rstrip(". "),
        visibility.rstrip(". "),
        "NO people, NO hands, NO faces",
        "Ultra-premium product commercial, 4K cinematic masterpiece",
    ]
    prompt = ". ".join(p for p in parts if p)

    # Truncate to 750 chars — extended from 700 to 750 to ensure both the scene atmosphere
    # and the product visibility hint fit within model limits.
    return prompt[:750]


def concat_clips(clips: list, out: str, svc: str) -> bool:
    try:
        if len(clips) == 0:
            return False

        extended = []
        for i, clip in enumerate(clips):
            ext_path = f"/tmp/{svc.lower()}_ext_{i}.mp4"
            try:
                r = subprocess.run(
                    ["ffmpeg", "-y", "-i", clip, "-filter:v",
                        "setpts=2.0*PTS", "-an", ext_path],
                    capture_output=True,
                    timeout=120
                )
                if r.returncode == 0 and Path(ext_path).exists() and Path(ext_path).stat().st_size > 50000:
                    extended.append(ext_path)
                    log(f"[{svc}] Clip {i + 1} extended 2x")
                else:
                    extended.append(clip)
            except:
                extended.append(clip)

        log(f"[{svc}] Extended {len(extended)} clips")

        if len(extended) == 1:
            import shutil
            shutil.copy(extended[0], out)
            return Path(out).stat().st_size > 50000

        log(f"[{svc}] Concat {len(extended)} clips...")
        with open("/tmp/concat.txt", "w") as f:
            for c in extended:
                f.write(f"file '{c}'\n")

        r = subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", "/tmp/concat.txt", "-c", "copy", out],
            capture_output=True,
            timeout=120
        )

        if r.returncode == 0 and Path(out).exists():
            size = Path(out).stat().st_size
            log(f"[{svc}] Done! {size / 1024 / 1024:.2f} MB")
            return size > 50000
    except Exception as e:
        log(f"[{svc}] Concat error: {e}")
    return False


class BaseVideoClient:
    name = "BASE"

    def get_acts(self, product: dict) -> list:
        """5개 영상 생성 (각 액트별 클립 → 합산 50초)"""
        topic = product.get("blog_topic", "default") if product else "default"

        story_override = product.get("story_override") if product else None
        prod_name = product.get("product_name", "") if product else ""
        if story_override:
            story = story_override
        else:
            story = get_story_template(topic, product_name=prod_name)

        visual = product.get("visual", "") if product else ""
        style = story.get("style", "cinematic")

        styles = _get_style_rotation()
        return [
            ("Act 1", story.get("act1", ""),
             styles[0], prod_name, visual, style),
            ("Act 2", story.get("act2", ""),
             styles[1], prod_name, visual, style),
            ("Act 3", story.get("act3", ""),
             styles[2], prod_name, visual, style),
            ("Act 4", story.get("act4", story.get("act1", "")),
             styles[3], prod_name, visual, style),
            ("Act 5", story.get("act5", story.get("act2", "")),
             styles[4], prod_name, visual, style),
        ]


class KlingClient(BaseVideoClient):
    name = "KLING"

    def __init__(self):
        self.access_key = Config.KLINGAI_ACCESS_KEY
        self.secret_key = Config.KLINGAI_SECRET_KEY
        self.base_url = "https://api.klingai.com/v1"

    def _get_token(self) -> Optional[str]:
        if not self.access_key or not self.secret_key:
            return None
        try:
            import jwt
            now = int(time.time())
            payload = {"iss": self.access_key,
                       "exp": now + 1800, "nbf": now - 5}
            token = jwt.encode(payload, self.secret_key, algorithm="HS256")
            if isinstance(token, bytes):
                token = token.decode('utf-8')
            return token
        except Exception as e:
            log(f"[KLING] Token error: {e}")
            return None

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        token = self._get_token()
        if not token:
            log("[KLING] No valid token")
            return False

        log("[KLING] Starting...")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }

        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/kling_{len(clips)}.mp4"
            act_prompt = build_act_prompt(
                act_desc, act_focus, name, visual, style)

            log(f"[KLING] {act_name}...")

            for attempt in range(2):
                try:
                    r = requests.post(
                        f"{self.base_url}/videos/text2video",
                        headers=headers,
                        json={
                            "prompt": act_prompt,
                            "model_name": "kling-v1",
                            "duration": "5",
                            "aspect_ratio": "9:16",
                            "mode": "std"
                        },
                        timeout=60
                    )

                    if r.status_code == 200:
                        task_id = r.json().get("data", {}).get("task_id")
                        if task_id:
                            log(f"[KLING] Task: {task_id}")
                            if self._wait(task_id, clip_path, headers):
                                clips.append(clip_path)
                                log(f"[KLING] {act_name} ✓")
                                break
                    elif r.status_code == 429:
                        if not clips:
                            log("[KLING] Rate limit on first act, giving up")
                            return False
                        wait = 30 * (attempt + 1)
                        log(f"[KLING] Rate limit, waiting {wait}s...")
                        time.sleep(wait)
                        token = self._get_token()
                        headers["Authorization"] = f"Bearer {token}"
                        continue
                    elif r.status_code == 402:
                        log("[KLING] No credits!")
                        return concat_clips(clips, out, "KLING") if clips else False
                    else:
                        log(f"[KLING] Error {r.status_code}: {r.text[:80]}")
                        break
                except Exception as e:
                    log(f"[KLING] {str(e)[:50]}")
                    break

            if clips:
                time.sleep(10)

        return concat_clips(clips, out, "KLING") if clips else False

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"{self.base_url}/videos/text2video/{task_id}",
                    headers=headers,
                    timeout=30
                )
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    status = data.get("task_status", "")
                    if status == "succeed":
                        videos = data.get("task_result", {}).get("videos", [])
                        if videos and videos[0].get("url"):
                            return download_video(videos[0]["url"], out, "KLING")
                    elif status == "failed":
                        log("[KLING] Task failed")
                        return False
            except:
                pass
            time.sleep(15)
        return False


class RunwayClient(BaseVideoClient):
    """Runway Veo3.1 - Moderation 통과용 간단 프롬프트"""
    name = "RUNWAY"

    def __init__(self):
        self.key = Config.RUNWAY_API_KEY
        self.base_url = "https://api.dev.runwayml.com/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False

        log("[RUNWAY] Starting...")

        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06"
        }

        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/runway_{len(clips)}.mp4"

            # 🆕 Moderation 통과용 간단한 프롬프트!
            clean_name = (name or "product")[:25]
            simple_prompt = self._build_simple_prompt(
                act_desc, clean_name, style)

            log(f"[RUNWAY] {act_name}...")
            log(f"[RUNWAY] Prompt: {simple_prompt[:80]}...")

            try:
                r = requests.post(
                    f"{self.base_url}/text_to_video",
                    headers=headers,
                    json={
                        "model": "veo3.1_fast",
                        "promptText": simple_prompt,
                        "duration": 4,
                        "ratio": "720:1280",
                    },
                    timeout=60
                )

                log(f"[RUNWAY] Response: {r.status_code}")

                if r.status_code in [200, 201]:
                    task_id = r.json().get("id")
                    log(f"[RUNWAY] Task ID: {task_id}")
                    if task_id and self._wait(task_id, clip_path, headers):
                        clips.append(clip_path)
                        log(f"[RUNWAY] {act_name} ✓")
                elif r.status_code == 402:
                    log("[RUNWAY] No credits!")
                    break
                elif r.status_code == 400:
                    try:
                        err = r.json()
                        err_msg = str(err).lower()
                    except Exception:
                        err_msg = r.text.lower()
                        err = r.text
                    if "credit" in err_msg or "insufficient" in err_msg:
                        log(f"[RUNWAY] No credits (400): {err}")
                        break
                    else:
                        log(f"[RUNWAY] Error 400: {r.text[:100]}")
                elif r.status_code == 429:
                    log("[RUNWAY] Rate limit, waiting...")
                    time.sleep(60)
                else:
                    log(f"[RUNWAY] Error: {r.status_code} - {r.text[:100]}")
            except Exception as e:
                log(f"[RUNWAY] {str(e)[:50]}")

        return concat_clips(clips, out, "RUNWAY") if clips else False

    def _build_simple_prompt(self, act_desc: str, product_name: str, style: str) -> str:
        """🆕 Moderation 통과용 간단한 프롬프트 생성"""

        # act_desc에서 핵심만 추출 (처음 100자)
        core_action = act_desc[:100].split(
            '.')[0] if act_desc else "Person in room"

        # 위험한 단어들 제거
        bad_words = ["CRITICAL", "IMPORTANT",
                     "RULES", "GROUNDED", "MUST", "VISIBLE"]
        for word in bad_words:
            core_action = core_action.replace(word, "")

        # 간단하고 안전한 프롬프트
        prompt = f"""A person casually using {product_name}. 
{core_action}. 
Soft natural lighting, modern interior, lifestyle photography style.
4K cinematic quality, smooth camera movement."""

        return prompt[:450]  # 안전하게 짧게

    def _wait(self, task_id: str, out: str, headers: dict) -> bool:
        start = time.time()
        while time.time() - start < 600:
            try:
                r = requests.get(
                    f"{self.base_url}/tasks/{task_id}",
                    headers=headers,
                    timeout=30
                )
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "")
                    log(f"[RUNWAY] Status: {status}")

                    if status == "SUCCEEDED":
                        outputs = data.get("output", [])
                        if outputs:
                            return download_video(outputs[0], out, "RUNWAY")
                    elif status == "FAILED":
                        failure = data.get("failure", "")
                        log(f"[RUNWAY] Failed: {failure[:80]}")
                        return False
            except Exception as e:
                log(f"[RUNWAY] Poll: {e}")
            time.sleep(15)

        log("[RUNWAY] Timeout")
        return False


class StabilityClient(BaseVideoClient):
    """Stability AI - Image generation + ffmpeg slideshow (Ken Burns effect)"""
    name = "STABILITY"

    def __init__(self):
        self.key = Config.STABILITY_API_KEY

    def get_acts(self, product: dict) -> list:
        """Stability needs 5 separate images for visual variety"""
        topic = product.get("blog_topic", "default") if product else "default"
        story_override = product.get("story_override") if product else None
        prod_name = product.get("product_name", "") if product else ""
        story = story_override if story_override else get_story_template(
            topic, product_name=prod_name)

        visual = product.get("visual", "") if product else ""
        style = story.get("style", "cinematic")

        styles = _get_style_rotation()
        return [
            ("Act 1", story.get("act1", ""),
             styles[0], prod_name, visual, style),
            ("Act 2", story.get("act2", ""),
             styles[1], prod_name, visual, style),
            ("Act 3", story.get("act3", ""),
             styles[2], prod_name, visual, style),
            ("Act 4", story.get("act4", story.get("act1", "")),
             styles[3], prod_name, visual, style),
            ("Act 5", story.get("act5", story.get("act2", "")),
             styles[4], prod_name, visual, style),
        ]

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            log("[STABILITY] No API key")
            return False

        log("[STABILITY] Starting (Image + Slideshow)...")

        clips = []
        for act_index, (act_name, act_desc, act_focus, name, visual, style) in enumerate(self.get_acts(product)):
            clip_path = f"/tmp/stability_{act_index}.mp4"
            img_path = f"/tmp/stability_{act_index}.png"
            act_prompt = build_act_prompt(
                act_desc, act_focus, name, visual, style)

            log(f"[STABILITY] {act_name}...")

            # Step 1: 이미지 생성
            log(f"[STABILITY] Generating image...")
            try:
                img_r = requests.post(
                    "https://api.stability.ai/v2beta/stable-image/generate/core",
                    headers={
                        "Authorization": f"Bearer {self.key}",
                        "Accept": "image/*"
                    },
                    files={"none": ""},
                    data={
                        "prompt": act_prompt[:1000],
                        "negative_prompt": "no brand logos, no brand names, no text on products, no fake labels, no fictional branding",
                        "output_format": "png",
                        "aspect_ratio": "9:16",
                    },
                    timeout=60
                )

                if img_r.status_code != 200:
                    log(
                        f"[STABILITY] Image error: {img_r.status_code} - {img_r.text[:100]}")
                    continue

                with open(img_path, "wb") as f:
                    f.write(img_r.content)
                log(f"[STABILITY] Image: {len(img_r.content) / 1024:.1f} KB")

            except Exception as e:
                log(f"[STABILITY] Image error: {e}")
                continue

            # Step 2: Image → slideshow with dramatic Ken Burns effect per clip
            if self._image_to_slideshow(img_path, clip_path, duration=7, clip_index=act_index):
                clips.append(clip_path)
                log(f"[STABILITY] {act_name} ✓")

        if not clips:
            return False

        if len(clips) == 1:
            import shutil
            shutil.copy(clips[0], out)
            return Path(out).stat().st_size > 50000

        return self._concat_with_transitions(clips, out)

    def _image_to_slideshow(self, img_path: str, out: str, duration: int = 7, clip_index: int = 0) -> bool:
        """Convert a still image to a video clip with dramatic Ken Burns effects per clip"""
        try:
            fps = 30
            total_frames = duration * fps

            # Ten distinct motion patterns — each day a random 5 are chosen via
            # day-seeded shuffle, so the combination changes daily while
            # remaining deterministic within the same calendar day.
            ken_burns_patterns = [
                # 0: Slow zoom IN — calm "intro" feel
                (
                    f"zoompan=z='min(1.0+on*0.003,1.4)'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='ih/2-(ih/zoom/2)'"
                ),
                # 1: Pan LEFT to RIGHT — "discovery" sweep, no zoom
                (
                    f"zoompan=z='1.2'"
                    f":x='(iw-iw/zoom)*on/{total_frames}'"
                    f":y='ih/2-(ih/zoom/2)'"
                ),
                # 2: Slow zoom OUT — "reveal" effect
                (
                    f"zoompan=z='if(eq(on,1),1.6,max(zoom-0.006,1.0))'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='ih/2-(ih/zoom/2)'"
                ),
                # 3: Diagonal drift top-left to bottom-right — "dramatic" movement
                (
                    f"zoompan=z='1.25'"
                    f":x='(iw-iw/zoom)*on/{total_frames}'"
                    f":y='(ih-ih/zoom)*on/{total_frames}'"
                ),
                # 4: Very slow zoom IN + subtle upward pan — "finale" intimacy
                (
                    f"zoompan=z='min(1.0+on*0.004,1.5)'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='max(ih/2-(ih/zoom/2)-on*0.4,0)'"
                ),
                # 5: Pan RIGHT to LEFT (reverse sweep)
                (
                    f"zoompan=z='1.2'"
                    f":x='(iw-iw/zoom)*(1-on/{total_frames})'"
                    f":y='ih/2-(ih/zoom/2)'"
                ),
                # 6: Top-to-bottom tilt
                (
                    f"zoompan=z='1.2'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='(ih-ih/zoom)*on/{total_frames}'"
                ),
                # 7: Bottom-to-top tilt
                (
                    f"zoompan=z='1.2'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='(ih-ih/zoom)*(1-on/{total_frames})'"
                ),
                # 8: Circular zoom — zoom in + gentle diagonal drift
                (
                    f"zoompan=z='min(1.0+on*0.004,1.45)'"
                    f":x='(iw-iw/zoom)*on/{total_frames}'"
                    f":y='(ih-ih/zoom)*(1-on/{total_frames})'"
                ),
                # 9: Slow drift — very gentle diagonal movement, barely perceptible
                (
                    f"zoompan=z='1.15'"
                    f":x='(iw-iw/zoom)*on/{total_frames*2}'"
                    f":y='(ih-ih/zoom)*on/{total_frames*2}'"
                ),
            ]

            # Build a day-seeded ordering so the 5 clips each use a different pattern
            # and the combination changes every calendar day.
            day_seed = _day_of_year()
            rng = random.Random(day_seed)
            pattern_order = list(range(len(ken_burns_patterns)))
            rng.shuffle(pattern_order)
            chosen_index = pattern_order[clip_index % len(pattern_order)]
            zoom_expr = ken_burns_patterns[chosen_index]

            zoom_expr += f":d={total_frames}:s=1080x1920:fps={fps}"

            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", img_path,
                "-vf", f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,{zoom_expr},scale=1080:1920",
                "-t", str(duration),
                "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                "-pix_fmt", "yuv420p",
                out,
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120)
            if result.returncode == 0:
                log(f"[STABILITY] Slideshow created: {out}")
                return True
            else:
                log(f"[STABILITY] ffmpeg error: {result.stderr[:200]}")
                return False
        except Exception as e:
            log(f"[STABILITY] Slideshow error: {e}")
            return False

    def _concat_with_transitions(self, clips: list, out: str) -> bool:
        """Concat clips with crossfade transitions using ffmpeg xfade filter.

        Supports 2–N clips.  The transition type is chosen deterministically
        by day-of-year so every calendar day has a distinct look.
        """
        try:
            fade_duration = 0.5
            clip_duration = 7.0
            offset = clip_duration - fade_duration  # 6.5s

            # Day-seeded transition selection for variety
            _xfade_transitions = [
                "fade", "fadeblack", "fadewhite",
                "slideleft", "slideright",
                "wipeleft", "wiperight",
                "dissolve", "smoothleft", "smoothright",
            ]
            day_seed = _day_of_year()
            rng = random.Random(day_seed)
            transition = rng.choice(_xfade_transitions)
            log(f"[STABILITY] Using xfade transition: {transition}")

            n = len(clips)

            if n == 2:
                cmd = [
                    "ffmpeg", "-y",
                    "-i", clips[0], "-i", clips[1],
                    "-filter_complex",
                    f"xfade=transition={transition}:duration={fade_duration}:offset={offset}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    out,
                ]
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=180)
                if result.returncode == 0 and Path(out).exists():
                    size = Path(out).stat().st_size
                    log(f"[STABILITY] Concat done: {size / 1024 / 1024:.2f} MB")
                    return size > 50000
                log(f"[STABILITY] xfade error: {result.stderr[:200]}")
                return False

            # 3+ clips: build a chained filter_complex so all clips are included
            input_args = []
            for clip in clips:
                input_args += ["-i", clip]

            # Build chained xfade filter: [0:v][1:v]xfade→[v01]; [v01][2:v]xfade→[v012]; …
            filter_parts = []
            prev_label = "[0:v]"
            for i in range(1, n):
                next_label = f"[outv]" if i == n - 1 else f"[v{i}]"
                clip_offset = clip_duration * i - fade_duration * i
                filter_parts.append(
                    f"{prev_label}[{i}:v]xfade=transition={transition}"
                    f":duration={fade_duration}:offset={clip_offset:.3f}{next_label}"
                )
                prev_label = next_label

            filter_complex = ";".join(filter_parts)

            cmd = [
                "ffmpeg", "-y",
                *input_args,
                "-filter_complex", filter_complex,
                "-map", "[outv]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "23",
                "-pix_fmt", "yuv420p",
                out,
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300)
            if result.returncode == 0 and Path(out).exists():
                size = Path(out).stat().st_size
                log(f"[STABILITY] Concat done: {size / 1024 / 1024:.2f} MB")
                return size > 50000
            log(f"[STABILITY] xfade error: {result.stderr[:200]}")
            return False
        except Exception as e:
            log(f"[STABILITY] Concat error: {e}")
            return False


class FalClient(BaseVideoClient):
    name = "FAL"

    def __init__(self, key: str = None):
        self.key = key or Config.FAL_KEY or os.getenv("FAL_KEY") or os.getenv(
            "FAL_API_KEY") or os.getenv("FALAI_API_KEY")

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        key = self.key or os.getenv("FAL_KEY") or os.getenv(
            "FAL_API_KEY") or os.getenv("FALAI_API_KEY")
        if not key:
            log("[FAL] No API key")
            return False
        self.key = key

        log("[FAL] Starting...")

        try:
            import fal_client
            os.environ["FAL_KEY"] = self.key

            clips = []
            for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
                clip_path = f"/tmp/fal_{len(clips)}.mp4"
                act_prompt = build_act_prompt(
                    act_desc, act_focus, name, visual, style)

                log(f"[FAL] {act_name}...")

                models = [
                    ("fal-ai/hunyuan-video",
                     {"prompt": act_prompt, "aspect_ratio": "9:16"}),
                    ("fal-ai/minimax-video",
                     {"prompt": act_prompt, "aspect_ratio": "9:16"}),
                    ("fal-ai/kling-video/v1.6/pro/text-to-video",
                     {"prompt": act_prompt, "duration": "10", "aspect_ratio": "9:16"}),
                ]

                success = False
                for model, params in models:
                    model_name = model.split("/")[-1]
                    try:
                        log(f"[FAL] Trying {model_name}...")
                        result = fal_client.subscribe(
                            model, arguments=params, with_logs=False)

                        url = None
                        if result and isinstance(result, dict):
                            # hunyuan-video returns {"video": {"url": ...}}
                            # minimax-video returns {"video": {"url": ...}} or {"video_url": ...}
                            video_field = result.get("video")
                            if isinstance(video_field, dict):
                                url = video_field.get("url")
                            elif isinstance(video_field, str):
                                url = video_field
                            url = url or result.get("video_url")

                        if url and download_video(url, clip_path, "FAL"):
                            clips.append(clip_path)
                            log(f"[FAL] {act_name} ✓ ({model_name})")
                            success = True
                            break
                    except Exception as e:
                        if "credit" in str(e).lower() or "402" in str(e):
                            log("[FAL] No credits!")
                            return concat_clips(clips, out, "FAL") if clips else False
                        log(f"[FAL] {model_name}: {str(e)[:80]}")

                if not success and clips:
                    break

            return concat_clips(clips, out, "FAL")
        except ImportError:
            log("[FAL] SDK not installed!")
        return False


class PolloClient(BaseVideoClient):
    name = "POLLO"

    def __init__(self):
        self.key = Config.POLLO_API_KEY
        self.base_url = "https://pollo.ai/api/platform"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False

        log("[POLLO] Starting...")

        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/pollo_{len(clips)}.mp4"
            act_prompt = build_act_prompt(
                act_desc, act_focus, name, visual, style)

            log(f"[POLLO] {act_name}...")
            try:
                r = requests.post(
                    f"{self.base_url}/generation/pollo/pollo-v2-0",
                    headers={"x-api-key": self.key,
                             "Content-Type": "application/json"},
                    json={"input": {"prompt": act_prompt,
                                    "length": 10, "resolution": "1080p"}},
                    timeout=60
                )

                if r.status_code == 200:
                    task_id = r.json().get("taskId")
                    if task_id and self._wait(task_id, clip_path):
                        clips.append(clip_path)
                        log(f"[POLLO] {act_name} ✓")
                elif r.status_code == 403 or "credit" in r.text.lower():
                    log("[POLLO] No credits!")
                    return concat_clips(clips, out, "POLLO") if clips else False
                else:
                    log(f"[POLLO] {r.status_code}")
            except Exception as e:
                log(f"[POLLO] {act_name}: {str(e)[:40]}")

        return concat_clips(clips, out, "POLLO")

    def _wait(self, task_id: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 900:
            try:
                r = requests.get(
                    f"{self.base_url}/task/{task_id}",
                    headers={"x-api-key": self.key},
                    timeout=30
                )
                if r.status_code == 200:
                    data = r.json()
                    status = data.get("status", "").lower()
                    if status in ["completed", "success", "done"]:
                        url = data.get("output", {}).get(
                            "video") or data.get("video_url")
                        if url:
                            return download_video(url, out, "POLLO")
                    elif status in ["failed", "error"]:
                        return False
            except:
                pass
            time.sleep(15)
        return False


class ReplicateClient(BaseVideoClient):
    name = "REPLICATE"

    def __init__(self):
        self.token = Config.REPLICATE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False

        log("[REPLICATE] Starting...")
        try:
            import replicate
            os.environ["REPLICATE_API_TOKEN"] = self.token

            clips = []
            for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
                clip_path = f"/tmp/rep_{len(clips)}.mp4"
                act_prompt = build_act_prompt(
                    act_desc, act_focus, name, visual, style)

                log(f"[REPLICATE] {act_name}...")

                models = [
                    ("minimax/video-01",
                     {"prompt": act_prompt, "prompt_optimizer": True}),
                    ("luma/ray", {"prompt": act_prompt}),
                ]

                success = False
                for model, params in models:
                    try:
                        log(f"[REPLICATE] Trying {model.split('/')[1]}...")
                        output = replicate.run(model, input=params)

                        url = None
                        if hasattr(output, 'read'):
                            if save_video_direct(output.read(), clip_path, "REPLICATE"):
                                clips.append(clip_path)
                                log(f"[REPLICATE] {act_name} ✓")
                                success = True
                                break
                        elif isinstance(output, str) and output.startswith('http'):
                            url = output
                        elif isinstance(output, dict):
                            url = output.get("video") or output.get("url")
                        elif isinstance(output, list) and output:
                            url = output[0] if isinstance(
                                output[0], str) else output[0].get("url")

                        if url and download_video(url, clip_path, "REPLICATE"):
                            clips.append(clip_path)
                            log(f"[REPLICATE] {act_name} ✓")
                            success = True
                            break
                    except Exception as e:
                        err = str(e)
                        if "402" in err or "credit" in err.lower():
                            log("[REPLICATE] No credits!")
                            return concat_clips(clips, out, "REPLICATE") if clips else False
                        log(f"[REPLICATE] {model.split('/')[1]}: {err[:40]}")

                if not success and clips:
                    break

            return concat_clips(clips, out, "REPLICATE")
        except ImportError:
            log("[REPLICATE] SDK not installed!")
        return False


class HuggingFaceClient(BaseVideoClient):
    name = "HF"

    def __init__(self):
        self.token = Config.HUGGINGFACE_API_TOKEN

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.token:
            return False

        log("[HF] Starting...")

        topic = product.get("blog_topic", "default") if product else "default"
        story = get_story_template(topic)
        name = product.get("product_name", "product") if product else "product"

        full_prompt = f"4K cinematic: {name}. {story['act1'][:30]}. {story['act2'][:30]}. NO TEXT."

        models = ["ByteDance/AnimateDiff-Lightning",
                  "ali-vilab/text-to-video-ms-1.7b"]
        headers = {"Authorization": f"Bearer {self.token}"}

        for model in models:
            try:
                log(f"[HF] {model.split('/')[1]}...")
                r = requests.post(
                    f"https://api-inference.huggingface.co/models/{model}",
                    headers=headers,
                    json={"inputs": full_prompt[:200]},
                    timeout=300
                )

                if r.status_code == 200 and len(r.content) > 50000:
                    if save_video_direct(r.content, out, "HF"):
                        log("[HF] ✓")
                        return True
                else:
                    log(f"[HF] {r.status_code}")
            except Exception as e:
                log(f"[HF] {str(e)[:40]}")
        return False


class LumaClient(BaseVideoClient):
    name = "LUMA"

    def __init__(self):
        self.key = Config.LUMA_API_KEY
        self.url = "https://api.lumalabs.ai/dream-machine/v1"

    def generate(self, prompt: str, out: str, product: dict = None) -> bool:
        if not self.key:
            return False

        log("[LUMA] Starting...")

        clips = []
        for act_name, act_desc, act_focus, name, visual, style in self.get_acts(product):
            clip_path = f"/tmp/luma_{len(clips)}.mp4"
            act_prompt = build_act_prompt(
                act_desc, act_focus, name, visual, style)

            log(f"[LUMA] {act_name}...")

            try:
                r = requests.post(
                    f"{self.url}/generations",
                    headers={"Authorization": f"Bearer {self.key}",
                             "Content-Type": "application/json"},
                    json={"prompt": act_prompt, "model": "ray-2",
                          "aspect_ratio": "9:16"},
                    timeout=60
                )

                if r.status_code in [200, 201]:
                    gid = r.json().get("id")
                    if gid and self._wait(gid, clip_path):
                        clips.append(clip_path)
                        log(f"[LUMA] {act_name} ✓ (ray-2)")
                elif "credit" in r.text.lower():
                    log("[LUMA] No credits!")
                    return concat_clips(clips, out, "LUMA") if clips else False
                else:
                    log(f"[LUMA] ray-2: {r.status_code}")
            except Exception as e:
                log(f"[LUMA] {str(e)[:40]}")

            if not clips:
                break

        return concat_clips(clips, out, "LUMA")

    def _wait(self, gid: str, out: str) -> bool:
        start = time.time()
        while time.time() - start < 900:
            try:
                r = requests.get(
                    f"{self.url}/generations/{gid}",
                    headers={"Authorization": f"Bearer {self.key}"},
                    timeout=30
                )
                if r.status_code == 200:
                    d = r.json()
                    if d.get("state") == "completed":
                        url = d.get("assets", {}).get("video")
                        if url:
                            return download_video(url, out, "LUMA")
                    if d.get("state") == "failed":
                        return False
            except:
                pass
            time.sleep(15)
        return False


class VideoGenerator:
    def __init__(self):
        self.services = {}
        self.credits = {}

        luma = check_luma_credits()
        stab = check_stability_credits()
        if luma:
            self.credits["luma"] = luma
        if stab:
            self.credits["stability"] = stab

        log("[INIT] === Checking Video Services ===")

        # Kling
        if Config.KLINGAI_ACCESS_KEY and Config.KLINGAI_SECRET_KEY:
            self.services["kling"] = KlingClient()
            log(f"[INIT] ✓ Kling (keys present)")
        else:
            log(f"[INIT] ✗ Kling - ACCESS: {bool(Config.KLINGAI_ACCESS_KEY)}, SECRET: {bool(Config.KLINGAI_SECRET_KEY)}")

        # Runway
        if Config.RUNWAY_API_KEY:
            self.services["runway"] = RunwayClient()
            log(f"[INIT] ✓ Runway")
        else:
            log("[INIT] ✗ Runway (no key)")

        # 🆕 Stability (Image-to-Video)
        if Config.STABILITY_API_KEY:
            self.services["stability"] = StabilityClient()
            log(f"[INIT] ✓ Stability (credits: {stab})")
        else:
            log("[INIT] ✗ Stability (no key)")

        # Fal - re-read env directly in case module was loaded before env was set
        fal_key = Config.FAL_KEY or os.getenv("FAL_KEY") or os.getenv(
            "FAL_API_KEY") or os.getenv("FALAI_API_KEY")
        if fal_key:
            self.services["fal"] = FalClient(fal_key)
            log(f"[INIT] ✓ Fal")
        else:
            log("[INIT] ✗ Fal (no key)")

        # Pollo
        if Config.POLLO_API_KEY:
            self.services["pollo"] = PolloClient()
            log(f"[INIT] ✓ Pollo")
        else:
            log("[INIT] ✗ Pollo (no key)")

        # Replicate
        if Config.REPLICATE_API_TOKEN:
            self.services["replicate"] = ReplicateClient()
            log(f"[INIT] ✓ Replicate")
        else:
            log("[INIT] ✗ Replicate (no token)")

        # HuggingFace - disabled: inference API text-to-video models are no longer active (410 Gone)
        # if Config.HUGGINGFACE_API_TOKEN:
        #     self.services["huggingface"] = HuggingFaceClient()
        #     log(f"[INIT] ✓ HuggingFace")
        # else:
        #     log("[INIT] ✗ HuggingFace (no token)")
        log("[INIT] ✗ HuggingFace (disabled — models no longer available)")

        # Luma (backup)
        if Config.LUMA_API_KEY:
            self.services["luma"] = LumaClient()
            log(f"[INIT] ✓ Luma (backup) - Credits: {luma}")
        else:
            log("[INIT] �� Luma (no key)")

        log(f"[INIT] === {len(self.services)} services ready ===")
        log(f"[INIT] Services: {list(self.services.keys())}")

    def _get_order(self) -> list:
        """크레딧 기반 + 랜덤 순서 — Stability 최후순"""

        # Tier 1: real video generators — shuffle so a different service is tried first each run
        tier1 = ["fal", "kling", "replicate", "pollo", "runway"]
        available_t1 = [s for s in tier1 if s in self.services]
        random.shuffle(available_t1)

        log(f"[ORDER] Available: {available_t1}")

        order = available_t1.copy()

        # Tier 2: backup services (kept in fixed order)
        if "huggingface" in self.services:
            order.append("huggingface")

        if "luma" in self.services:
            order.append("luma")

        # Tier 3: Stability (image+Ken Burns slideshow) is an absolute last resort
        if "stability" in self.services:
            order.append("stability")

        log(f"[ORDER] Final: {' → '.join(order)}")

        return order

    def generate(self, prompt: str, out: str, product: dict = None) -> Tuple[bool, str]:
        order = self._get_order()

        if not order:
            log("[GEN] No services!")
            order = list(self.services.keys())

        log(f"[GEN] Trying: {order}")

        for name in order:
            if name not in self.services:
                continue

            log(f"\n{'=' * 25}\n[GEN] {name.upper()}\n{'=' * 25}")
            try:
                result = self.services[name].generate(prompt, out, product)
                if result:
                    return True, name.capitalize()
                log(f"[GEN] {name} failed, next...")
            except Exception as e:
                log(f"[GEN] {name} error: {str(e)[:80]}")

        # 모두 실패 시 Luma 강제
        if "luma" in self.services and "luma" not in order:
            log("\n[GEN] All failed, forcing Luma...")
            try:
                if self.services["luma"].generate(prompt, out, product):
                    return True, "Luma (forced)"
            except Exception as e:
                log(f"[GEN] Luma error: {e}")

        return False, "None"

    def get_credits(self) -> dict:
        return self.credits


def _add_bgm_from_youtube(video_path: str, youtube_url: str) -> Optional[str]:
    """Download audio from a YouTube URL and merge it as BGM into the video.

    Returns the path of the merged video file, or None if the operation fails
    (in which case the original silent video is kept as-is).
    """
    if not youtube_url or ("youtube" not in youtube_url and "youtu.be" not in youtube_url):
        log("[BGM] No valid YouTube URL, skipping BGM")
        return None

    audio_tmpl = "/tmp/bgm_audio.%(ext)s"
    audio_final = "/tmp/bgm_audio.mp3"
    bgm_path = video_path.replace(".mp4", "_bgm.mp4")

    try:
        # Remove stale audio file if present
        if os.path.exists(audio_final):
            os.remove(audio_final)

        log(f"[BGM] Downloading audio: {youtube_url[:60]}...")
        dl_result = subprocess.run(
            [
                "yt-dlp", "-x", "--audio-format", "mp3",
                "--audio-quality", "5",
                "-o", audio_tmpl,
                youtube_url,
            ],
            capture_output=True, text=True, timeout=90,
        )

        if dl_result.returncode != 0 or not os.path.exists(audio_final):
            log(
                f"[BGM] yt-dlp failed (rc={dl_result.returncode}): {dl_result.stderr[:120]}")
            return None

        log("[BGM] Audio downloaded, merging with video...")
        merge_result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", video_path,
                "-i", audio_final,
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                bgm_path,
            ],
            capture_output=True, text=True, timeout=180,
        )

        if merge_result.returncode == 0 and os.path.exists(bgm_path):
            log("[BGM] ✅ BGM merged successfully")
            return bgm_path

        log(
            f"[BGM] ffmpeg merge failed (rc={merge_result.returncode}): {merge_result.stderr[:120]}")
        return None

    except FileNotFoundError as e:
        log(f"[BGM] Tool not found ({e}), skipping BGM")
        return None
    except Exception as e:
        log(f"[BGM] Error: {e}")
        return None
    finally:
        if os.path.exists(audio_final):
            try:
                os.remove(audio_final)
            except Exception:
                pass


def main():
    log(f"{'=' * 40}\n[SHORTS] v4.7 {datetime.now().isoformat()}\n{'=' * 40}")
    Config.OUTPUT_DIR.mkdir(exist_ok=True)
    Config.ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = str(Config.OUTPUT_DIR / "video.mp4")
    credits = {}
    topic_info = {}

    try:
        log("\n[0] Credits...")
        credits = check_all_credits()

        expected_topic = Config.CATEGORY
        log(f"[TOPIC] Expected: '{expected_topic}'")

        log("\n[1] Topic...")
        if 'shared.daily_topic' in sys.modules:
            del sys.modules['shared.daily_topic']

        try:
            from shared.daily_topic import get_log_buffer, load_shared_topic
            shared = load_shared_topic()
            _log_buffer.extend(get_log_buffer())

            product = {
                "product_name": shared.get("product_name", "Product"),
                "blog_topic": shared.get("blog_topic", "default"),
                "visual": shared.get("shorts_visual", ""),
                "story_override": shared.get("story_override"),
                "source_url": shared.get("source_url", ""),
                "search": shared.get("search", ""),
            }

            actual_topic = product["blog_topic"]
            topic_matched = (
                not expected_topic or
                expected_topic.lower() == "auto" or
                expected_topic.lower() == actual_topic.lower()
            )

            topic_info = {
                "expected": expected_topic if expected_topic and expected_topic.lower() != "auto" else "(auto)",
                "actual": actual_topic,
                "matched": topic_matched
            }

            if topic_matched:
                log(f"[TOPIC] ✅ {actual_topic}")
            else:
                log(
                    f"[TOPIC] ⚠️ Mismatch! Want: {expected_topic}, Got: {actual_topic}")

            log(f"[TOPIC] {product['blog_topic']} → {product['product_name']}")
        except Exception as e:
            log(f"[TOPIC] Error: {e}")
            product = {"product_name": "Product",
                       "blog_topic": "default", "visual": ""}
            topic_info = {"expected": expected_topic,
                          "actual": "default", "matched": False}

        name = product['product_name']

        log("\n[2] Video...")
        story_override = product.get("story_override")
        if story_override:
            story = story_override
            log(f"[STORY] Override: {story.get('product_name', 'N/A')}")
        else:
            story = get_story_template(product["blog_topic"])
            log(f"[STORY] Template: {product['blog_topic']}")

        generator = VideoGenerator()
        credits = generator.get_credits()
        success, svc = generator.generate("", out, product)

        if not success:
            send_telegram(f"❌ 생성 실패\n\n📦 {name}", False, credits, topic_info)
            return False

        log(f"\n[SUCCESS] {svc}")

        # BGM: music topic → overlay the song's audio onto the silent video
        if product.get("blog_topic", "").lower() == "music" and product.get("source_url"):
            bgm_out = _add_bgm_from_youtube(out, product["source_url"])
            if bgm_out:
                out = bgm_out

        log("\n[3] Links...")
        search_query = story.get(
            "search", "") or product.get("search", "") or name

        if isinstance(search_query, (list, tuple)):
            if len(search_query) > 1:
                search_query = str(search_query[1])
            elif len(search_query) == 1:
                search_query = str(search_query[0])
            else:
                search_query = name

        search_query = str(search_query) if search_query else name

        log(f"[LINKS] Search: {search_query}")
        links = AffiliateLinkGenerator.generate_all(search_query)

        log("\n[4] Upload...")
        title = f"{name} - Today's Pick"[:100]
        desc = f"✨ {name}\n\n🛒 {links['coupang']}\n🌐 {links['amazon']}\n\n#shorts"

        try:
            from shorts.youtube_uploader import upload_video
            vid = upload_video(file_path=out, title=title,
                               description=desc, privacy=Config.YOUTUBE_PRIVACY)
            url = f"https://youtube.com/shorts/{vid}"
            log(f"\n[DONE] ✅ {url}")
            send_telegram(
                f"🎬 완료!\n\n📦 {name}\n🎥 {svc}\n🔗 {url}", True, credits, topic_info)
        except Exception as e:
            err = str(e)
            if "exceeded the number" in err or "quota" in err.lower() or "uploadLimitExceeded" in err:
                log("[UPLOAD] ⚠️ YouTube daily quota exceeded! Video saved for retry.")
                retry_path = Config.ARTIFACTS_DIR / \
                    f"retry_{datetime.now().strftime('%Y%m%d_%H%M')}.mp4"
                try:
                    shutil.copy(out, retry_path)
                    log(f"[UPLOAD] Saved to {retry_path}")
                    send_telegram(
                        f"⚠️ YouTube 업로드 쿼터 초과\n\n📦 {name}\n🎥 {svc}\n💾 영상 저장됨: {retry_path.name}\n\n내일 재업로드 필요",
                        False, credits, topic_info)
                except Exception as copy_err:
                    log(f"[UPLOAD] Failed to save retry file: {copy_err}")
                    send_telegram(
                        f"⚠️ YouTube 업로드 쿼터 초과\n\n📦 {name}\n🎥 {svc}\n\n내일 재업로드 필요",
                        False, credits, topic_info)
            else:
                log(f"[UPLOAD] Error: {err[:80]}")
                send_telegram(
                    f"🎬 영상 완료, 업로드 실패\n\n📦 {name}\n🎥 {svc}", False, credits, topic_info)

        return True

    except Exception as e:
        log(f"\n[FAILED] {e}")
        send_telegram(f"실패: {e}", False, credits, topic_info)
        return False


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
