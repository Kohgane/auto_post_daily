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
        "act1": "Premium home theater product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a dark marble surface, brand logo brilliantly spotlit and clearly visible on front face, pastel accent lighting, neon ambient glow from screen behind, geometric precision, slow deliberate push-in revealing every premium detail",
        "act2": "Golden-hour home theater product showcase for {product_name}: dramatic volumetric light beams illuminate product as the star from above in a dimly lit cinematic room, brand name sharply in focus under golden rim lighting, neon light reflections on product surfaces, slow orbital camera sweep revealing premium design",
        "act3": "Luxury product studio close-up of {product_name}: packaging and brand logo as a precious artifact on dark velvet in moody home theater setting, product name clearly legible in rich jewel-tone light, mystical fog particles swirling, extreme shallow depth of field on brand markings, anamorphic lens flare",
        "act4": "Dramatic low-angle product ad for {product_name}: product shot from below with brand/logo prominently facing camera, dark cinematic room with neon accent glow behind, bold saturated colors, intense sharp shadows, product identity as the powerful centerpiece",
        "act5": "Emotional product finale for {product_name}: product naturally placed in magical golden home theater glow, brand/logo gently highlighted by ethereal light, product as the clear hero leaving a lasting impression, breathtaking wide composition",
        "emotion": "comfort, unwinding",
        "style": "cinematic product commercial masterpiece",
        "search": "4k streaming device smart tv stick hdr"
    },
    "fashion": {
        "act1": "Premium fashion product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark velvet display platform in a luxury boutique, brand tag/label clearly visible, pastel color palette, geometric props, designer store ambient light, slow deliberate push-in",
        "act2": "Golden-hour fashion product showcase for {product_name}: slow-motion orbital sweep around product on a fashion runway surface, golden rim lighting revealing brand label and design details on every texture and stitch, dramatic studio lighting, product identity clearly present",
        "act3": "Luxury product artistry close-up of {product_name}: product as precious artifact with brand logo/tag naturally visible on mirrored vanity table, rich jewel-tone background, baroque luxury composition, mystical fog, every frame a masterpiece",
        "act4": "Dramatic low-angle fashion product ad for {product_name}: product shot from below with brand/logo facing camera against a chic fashion studio backdrop, bold saturated colors, sharp contrasts, product design powerfully present",
        "act5": "Emotional fashion product finale for {product_name}: product naturally placed in impossibly beautiful fashion atelier with golden hour light through tall windows, brand identity gently highlighted, vibrant neon and warm tones, emotional golden backlighting",
        "emotion": "everyday confidence",
        "style": "cinematic product commercial masterpiece",
        "search": "leather crossbody bag genuine leather shoulder bag"
    },
    "k-beauty": {
        "act1": "Premium K-beauty product commercial starring {product_name}: symmetric composition with product as the undisputed hero on white marble bathroom counter, brand labels and product names clearly visible, pastel morning mist, warm backlight halo, geometric arrangement, slow elegant push-in",
        "act2": "Golden-hour beauty product showcase for {product_name}: dramatic god rays through frosted bathroom window illuminate product as the star, brand names and product labels sharply in focus, golden rim lighting on translucent packaging, slow orbital sweep",
        "act3": "Luxury K-beauty product studio close-up of {product_name}: product as precious jewel on dark velvet beside Korean beauty vanity mirror, brand names clearly legible, rich jewel-tone color grading, mystical atmospheric particles, extreme shallow depth of field",
        "act4": "Dramatic low-angle beauty product ad for {product_name}: product from below with brand labels prominently facing camera against bathroom mirror, bold color contrasts, sharp dynamic shadows, product identity powerfully present",
        "act5": "Emotional K-beauty product finale for {product_name}: product naturally placed in magical golden skincare shelf setting, brand/logos gently highlighted, product as the clear hero leaving lasting impression, warm nostalgic light through sheer curtains",
        "emotion": "effortless routine",
        "style": "cinematic product commercial masterpiece",
        "search": "korean skincare serum hyaluronic acid vitamin c"
    },
    "music": {
        "act1": "Premium audio product commercial starring {product_name}: symmetric pastel-toned music studio composition with product as the undisputed hero, brand logo brilliantly spotlit and clearly visible, geometric props flanking the product, vinyl records and instruments softly blurred behind, warm accent light highlighting product identity, slow deliberate push-in",
        "act2": "Golden-hour audio product showcase for {product_name}: single dramatic warm beam of light illuminating product as the star from above in a music studio, brand logo and product details sharply revealed, volumetric dust particles, slow orbital camera sweep around the product",
        "act3": "Luxury audio product studio close-up of {product_name}: product as a precious artifact on dark velvet beside a vintage turntable, brand/logo clearly and prominently visible, rich jewel-tone background, mystical fog, golden candlelight caressing premium product surfaces",
        "act4": "Dramatic low-angle audio product ad for {product_name}: product shot from below with brand logo prominently facing camera in dramatic studio light, bold color contrast, saturated warm tones, product identity powerfully and unmistakably present",
        "act5": "Emotional audio product finale for {product_name}: product naturally placed as the hero in a magical golden sunset music room, brand gently highlighted by ethereal particles, product leaving a lasting and unforgettable impression, warm nostalgic light through clouds",
        "emotion": "personal escape",
        "style": "cinematic product commercial masterpiece",
        "search": "wireless noise cancelling headphones bluetooth over ear"
    },
    "coffee": {
        "act1": "Premium coffee product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a rustic wooden cafe counter, brand label clearly visible on packaging, pastel morning light, geometric symmetry, coffee shop ambient warmth, slow push-in",
        "act2": "Golden-hour coffee product showcase for {product_name}: god rays through cafe window illuminate product as the star, brand name and label sharply illuminated in golden light, orbital camera sweep, ethereal steam rising around the product, breathtaking detail",
        "act3": "Luxury coffee product studio close-up of {product_name}: product as precious still life artifact on weathered cafe table, brand logo clearly legible, rich amber jewel tones, mystical steam fog swirling, rain on window in background, painterly masterpiece",
        "act4": "Dramatic low-angle coffee product ad for {product_name}: product shot from below with brand/logo prominently facing camera on cafe counter, bold saturated warm tones, sharp dramatic shadows, product identity powerfully present",
        "act5": "Emotional coffee product finale for {product_name}: product naturally placed as the hero in magical morning cafe setting, brand highlighted by ethereal steam, product leaving lasting impression, warm nostalgic golden rays through cafe window",
        "emotion": "morning necessity",
        "style": "cinematic product commercial masterpiece",
        "search": "pour over coffee maker dripper gooseneck kettle"
    },
    "k-cafe": {
        "act1": "Premium cafe product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a Korean cafe wooden table, brand logo clearly visible, pastel wooden surface, soft spotlight on product identity, latte art and ceramic cups softly blurred behind, slow meditative push-in",
        "act2": "Golden-hour cafe product showcase for {product_name}: golden light through cafe window catching product as the star, brand label sharply illuminated, volumetric steam particles, slow push-in revealing product design and premium details",
        "act3": "Luxury cafe product artistry close-up of {product_name}: product as precious artifact by rain-streaked Korean cafe window, brand/logo clearly present as the hero, rich warm jewel tones, mystical steam fog, beautifully lit with ambient cafe glow",
        "act4": "Dramatic low-angle cafe product ad for {product_name}: product shot from below with brand/logo prominently facing camera on cafe counter, bold color contrast, saturated warm and cool tones, product powerfully present",
        "act5": "Emotional cafe product finale for {product_name}: product naturally placed as the hero in magical misty Korean cafe morning, brand gently highlighted, product leaving lasting visual impression, ethereal steam, warm nostalgic golden light",
        "emotion": "weekend slowness",
        "style": "cinematic product commercial masterpiece",
        "search": "artisan coffee dripper hand drip pour over set"
    },
    "fitness": {
        "act1": "Premium fitness product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark gym rubber floor, brand logo and product display clearly visible, neon accent lighting in geometric pattern, exercise equipment softly blurred in background, slow push-in",
        "act2": "Golden-hour fitness product showcase for {product_name}: slow-motion orbital sweep around product on a gym weight bench, brand logo and product display sharply in focus, golden rim lighting on premium materials, hyper-detailed textures, pre-dawn gym atmosphere",
        "act3": "Luxury fitness product close-up of {product_name}: product as powerful artifact with brand/logo clearly present on an exercise mat, rich vivid jewel tones, dramatic atmospheric particles, gym mirror in background, product identity powerfully in every frame",
        "act4": "Dramatic low-angle fitness product ad for {product_name}: product from below with brand logo prominently facing camera on outdoor dawn training ground, bold saturated neon colors, sharp contrasts, product design dynamic and powerful",
        "act5": "Emotional fitness product finale for {product_name}: product naturally placed as the hero in golden morning gym light, brand gently highlighted, product leaving a lasting motivational impression, ethereal dust particles, warm aspirational rays",
        "emotion": "personal progress",
        "style": "cinematic product commercial masterpiece",
        "search": "fitness tracker smart band heart rate monitor waterproof"
    },
    "health": {
        "act1": "Premium wellness product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean white bathroom counter, brand logo clearly visible, soft pastel dawn light through frosted window, geometric calm, slow gentle push-in",
        "act2": "Golden-hour wellness product showcase for {product_name}: soft golden dawn rays illuminate product as the star on a natural light windowsill, brand name clearly in focus, volumetric morning light, slow push-in revealing every premium detail",
        "act3": "Luxury wellness product studio close-up of {product_name}: product as precious wellness artifact with brand/logo clearly present on a wooden nature-inspired surface, rich warm jewel tones, soft mystical morning fog, botanical elements in background, painterly composition",
        "act4": "Dramatic wellness product ad for {product_name}: product on sunlit natural wood table with brand label naturally visible as the hero, warm golden tracking shot, lush green nature background softly blurred, shallow depth of field, product powerfully present",
        "act5": "Emotional wellness product finale for {product_name}: product naturally placed as the hero in golden morning setting, brand gently highlighted, product leaving a lasting impression, ethereal light particles, warm nostalgic rays through bedroom window",
        "emotion": "mindful morning",
        "style": "cinematic product commercial masterpiece",
        "search": "health fitness tracker sleep monitor step counter"
    },
    "travel": {
        "act1": "Premium travel product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark terminal floor, brand logo and label clearly visible, geometric light patterns from airport windows, pastel accent hues, distant gates softly blurred, slow push-in",
        "act2": "Golden-hour travel product showcase for {product_name}: slow orbital sweep around product as the star, brand logo sharply illuminated, golden rim lighting on premium surfaces, massive airport terminal windows behind, product identity clearly revealed",
        "act3": "Luxury travel product artistry close-up of {product_name}: product as precious artifact with brand/logo clearly present before massive airport panoramic windows, rich jewel-tone light, departures board softly glowing in background, product name powerfully visible",
        "act4": "Dramatic low-angle travel product ad for {product_name}: product from below with brand logo prominently facing camera in dramatic terminal corridor light, bold color contrast, saturated warm and cool tones, product identity powerfully present",
        "act5": "Emotional travel product finale for {product_name}: product naturally placed by gate window as the hero in golden afternoon light, aircraft and runway in golden blur behind, product leaving lasting impression, emotional lens flare, aspirational composition",
        "emotion": "travel excitement",
        "style": "cinematic product commercial masterpiece",
        "search": "carry on luggage spinner suitcase lightweight"
    },
    "book": {
        "act1": "Premium hardcover book product commercial starring {product_name}: symmetric composition with book as the undisputed hero on a dark wooden table, cover title and art clearly visible, warm spotlight, geometric precision, slow deliberate push-in",
        "act2": "Golden-hour book product showcase for {product_name}: dramatic warm god rays illuminate book cover as the star, title and cover design sharply in focus, golden rim lighting on binding and pages, slow orbital camera sweep revealing every detail",
        "act3": "Luxury book product studio close-up of {product_name}: book as precious artifact with cover art and title clearly legible, rich warm jewel tones, mystical atmospheric dust particles, candle-like golden lamp light, painterly masterpiece",
        "act4": "Dramatic book product ad for {product_name}: book with cover facing camera, title and design prominently visible against warm evening light, bold warm tones, product identity powerfully present",
        "act5": "Emotional book product finale for {product_name}: book naturally placed as the hero in magical reading nook with title gently highlighted, product leaving lasting impression, ethereal dust particles, warm nostalgic lamp light",
        "emotion": "intellectual discovery",
        "style": "cinematic product commercial masterpiece",
        "search": "book reading lamp clip-on LED desk light"
    },
    "science": {
        "act1": "Premium science product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean lab counter, brand logo and model clearly visible, cool blue-white accent lighting, geometric precision, slow push-in",
        "act2": "Golden-hour science product showcase for {product_name}: dramatic god rays through lab window illuminate product as the star, brand name and design sharply in focus, golden rim lighting on premium surfaces, slow orbital camera sweep",
        "act3": "Luxury science product studio close-up of {product_name}: product as precious scientific artifact with brand/logo clearly present, rich cool jewel tones, mystical atmospheric particles, lab bokeh in background, painterly masterpiece",
        "act4": "Dramatic low-angle science product ad for {product_name}: product from below with brand logo prominently facing camera against laboratory backdrop, bold saturated cool tones, sharp dramatic shadows, product powerfully present",
        "act5": "Emotional science product finale for {product_name}: product naturally placed as the hero on a beautiful lab bench, brand gently highlighted, product leaving lasting impression, golden light, ethereal particles",
        "emotion": "scientific discovery",
        "style": "cinematic product commercial masterpiece",
        "search": "digital microscope science kit laboratory"
    },
    "self-improvement": {
        "act1": "Premium self-improvement product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean desk, brand name and cover clearly visible, warm morning spotlight, geometric precision, slow deliberate push-in",
        "act2": "Golden-hour self-improvement product showcase for {product_name}: dramatic warm god rays illuminate product as the star, brand name and design sharply in focus, golden rim lighting on premium surfaces, slow orbital sweep",
        "act3": "Luxury self-improvement product studio close-up of {product_name}: product as precious artifact with brand/logo clearly present on wooden desk, rich warm jewel tones, mystical atmospheric dust particles, candle-like morning light, painterly masterpiece",
        "act4": "Dramatic self-improvement product ad for {product_name}: product with brand facing camera against bright morning window, title and design prominently visible, bold warm tones, product identity powerfully present",
        "act5": "Emotional self-improvement product finale for {product_name}: product naturally placed as the hero on a beautiful organized desk, brand gently highlighted, product leaving lasting impression, ethereal golden morning light",
        "emotion": "personal transformation",
        "style": "cinematic product commercial masterpiece",
        "search": "daily planner journal self improvement notebook"
    },
    "blockchain": {
        "act1": "Premium crypto product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark desk, brand logo and model name clearly visible, cool blue neon accent, geometric precision, glowing crypto charts on monitor softly blurred behind, slow dramatic push-in",
        "act2": "Golden-hour crypto product showcase for {product_name}: slow orbital sweep around product as the star, brand logo and product name sharply illuminated by cool blue rim lighting, multi-monitor trading setup glowing in background, every premium button and surface revealed",
        "act3": "Luxury crypto product close-up of {product_name}: product as powerful arcane artifact with brand/logo clearly present, rich cool jewel tones, mystical blue atmospheric particles, holographic blockchain visualization in background, product identity unmistakably present",
        "act4": "Dramatic low-angle crypto product ad for {product_name}: product from below with brand logo prominently facing camera against neon-lit multi-monitor background, bold saturated cool tones, sharp contrasts, product identity powerfully present",
        "act5": "Emotional crypto product finale for {product_name}: product naturally placed as the hero in spectacular multi-monitor setup, brand gently highlighted, product leaving lasting impression, glowing charts and crypto data, vibrant neon and deep blue tones",
        "emotion": "crypto confidence",
        "style": "cinematic product commercial masterpiece",
        "search": "hardware wallet crypto ledger trezor"
    },
    "it-tech": {
        "act1": "Premium tech product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean premium desk setup, brand logo and model clearly visible, RGB accent lighting in geometric pattern, keyboard and monitor softly blurred behind, slow revealing push-in",
        "act2": "Golden-hour tech product showcase for {product_name}: slow orbital sweep around product on a premium battlestation desk, brand logo and product design sharply illuminated by golden rim lighting and RGB reflections, hyper-detailed textures catching spectacular light",
        "act3": "Luxury tech product close-up of {product_name}: product as precious high-tech artifact with brand/logo clearly present on clean white desk with dramatic RGB backdrop, rich RGB jewel tones, dramatic atmospheric particles, product identity powerfully in every frame",
        "act4": "Dramatic low-angle tech product ad for {product_name}: product from below with brand logo prominently facing camera against RGB-lit setup, bold saturated colors, sharp contrasts, product powerfully present",
        "act5": "Emotional tech product finale for {product_name}: product naturally placed as the hero in complete premium battlestation, brand/logo naturally highlighted, product leaving lasting impression, spectacular RGB light, vibrant neon tones",
        "emotion": "tech satisfaction",
        "style": "cinematic product commercial masterpiece",
        "search": "mechanical keyboard rgb gaming setup"
    },
    "tech": {
        "act1": "Premium tech product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean premium desk setup, brand logo and model clearly visible, RGB accent lighting in geometric pattern, monitor and accessories softly blurred behind, slow revealing push-in",
        "act2": "Golden-hour tech product showcase for {product_name}: slow orbital sweep around product on a premium tech desk, brand logo and product design sharply illuminated by golden rim lighting and RGB reflections, hyper-detailed textures catching spectacular light",
        "act3": "Luxury tech product close-up of {product_name}: product as precious high-tech artifact with brand/logo clearly present, rich RGB jewel tones, dramatic atmospheric particles, product identity powerfully in every frame",
        "act4": "Dramatic low-angle tech product ad for {product_name}: product from below with brand logo prominently facing camera against RGB-lit ceiling, bold saturated colors, sharp contrasts, product powerfully present",
        "act5": "Emotional tech product finale for {product_name}: product naturally placed as the hero in complete premium battlestation, brand/logo naturally highlighted, product leaving lasting impression, spectacular RGB light, vibrant neon tones",
        "emotion": "tech satisfaction",
        "style": "cinematic product commercial masterpiece",
        "search": "mechanical keyboard rgb gaming setup"
    },
    "economy": {
        "act1": "Premium finance product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean office desk, brand name/logo clearly visible, warm spotlight, geometric precision, financial documents and planner softly blurred behind, slow push-in",
        "act2": "Golden-hour finance product showcase for {product_name}: dramatic warm god rays through office window illuminate product as the star, brand name and design sharply in focus, golden rim lighting on premium surfaces, slow orbital sweep",
        "act3": "Luxury finance product close-up of {product_name}: product as precious professional artifact with brand/logo clearly present on a mahogany desk, rich warm jewel tones, mystical atmospheric particles, candle-like golden office light, painterly masterpiece",
        "act4": "Dramatic low-angle finance product ad for {product_name}: product from below with brand logo prominently facing camera against morning office window light, bold saturated warm tones, product identity powerfully present",
        "act5": "Emotional finance product finale for {product_name}: product naturally placed as the hero in complete premium office desk setup, brand/product naturally highlighted, product leaving lasting impression, golden morning office light, fluid camera movement",
        "emotion": "financial control",
        "style": "cinematic product commercial masterpiece",
        "search": "budget planner financial notebook organizer"
    },
    "finance": {
        "act1": "Premium finance product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a clean office desk, brand name/logo clearly visible, warm spotlight, geometric precision, financial charts and documents softly blurred behind, slow push-in",
        "act2": "Golden-hour finance product showcase for {product_name}: dramatic warm god rays through office window illuminate product as the star, brand name and design sharply in focus, golden rim lighting on premium surfaces, slow orbital sweep",
        "act3": "Luxury finance product close-up of {product_name}: product as precious professional artifact with brand/logo clearly present on a mahogany desk, rich warm jewel tones, mystical atmospheric particles, candle-like golden office light, painterly masterpiece",
        "act4": "Dramatic low-angle finance product ad for {product_name}: product from below with brand logo prominently facing camera against morning office window light, bold saturated warm tones, product identity powerfully present",
        "act5": "Emotional finance product finale for {product_name}: product naturally placed as the hero in complete premium office desk setup, brand/product naturally highlighted, product leaving lasting impression, golden morning office light, fluid camera movement",
        "emotion": "financial control",
        "style": "cinematic product commercial masterpiece",
        "search": "budget planner financial notebook organizer"
    },
    "living": {
        "act1": "Premium home product commercial starring {product_name}: symmetric composition with product as the undisputed hero on a premium living room shelf, brand/package clearly visible, soft spotlight highlights brand logo, pastel accent hues, cozy home interior softly blurred behind, slow push-in",
        "act2": "Golden-hour home product showcase for {product_name}: dramatic god rays through living room window illuminate product as the star, brand name and label sharply in focus, golden rim lighting, slow orbital sweep revealing premium details",
        "act3": "Luxury home product close-up of {product_name}: product as precious artifact with brand/logo clearly present on a styled home shelf, rich jewel-tone color grading, mystical atmospheric particles, product name legible, warm home interior backdrop, painterly masterpiece",
        "act4": "Dramatic low-angle home product ad for {product_name}: product from below with brand logo prominently facing camera, cozy living room golden light behind, bold saturated colors, sharp contrasts, product identity powerfully present",
        "act5": "Emotional home product finale for {product_name}: product naturally placed as the hero on a beautifully styled shelf in golden living space, brand/logo gently highlighted, product leaving lasting impression, ethereal particles, breathtaking composition",
        "emotion": "home comfort",
        "style": "cinematic product commercial masterpiece",
        "search": "living home decor lifestyle product"
    },
    "default": {
        "act1": "Premium product commercial starring {product_name}: symmetric composition with product as the undisputed hero on dark surface, brand logo brilliantly spotlit and clearly visible, single warm spotlight, geometric precision, pastel accent hues, slow push-in",
        "act2": "Golden-hour product showcase for {product_name}: dramatic volumetric light beams illuminate product as the star, brand name and packaging details sharply in focus, golden rim lighting on every surface, slow orbital camera sweep",
        "act3": "Luxury product studio close-up of {product_name}: product packaging and brand logo as a precious artifact on dark velvet, product name clearly legible, rich jewel-tone color grading, mystical atmospheric fog and particles",
        "act4": "Dramatic low-angle product ad for {product_name}: product from below with brand/logo prominently facing camera against dramatic light, bold saturated colors, sharp contrasts, product identity powerfully present",
        "act5": "Emotional product finale for {product_name}: product naturally placed as the hero in impossibly beautiful aspirational setting, brand/logo gently highlighted leaving lasting impression, ethereal golden particles, breathtaking wide composition",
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


def get_story_template(topic: str, override: dict = None, product_name: str = "") -> dict:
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

    if not product_name:
        return template

    # Substitute {product_name} placeholders with the actual product name
    safe_pname = product_name.replace("{", "(").replace("}", ")")
    result = {}
    for k, v in template.items():
        if isinstance(v, str):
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
    "k-beauty": "skincare bottles with Korean text labels",
    "k-cafe": "a premium coffee cup or cafe product",
    "tech": "a modern electronic device with subtle LED indicators",
    "fashion": "a premium fashion accessory with visible brand tag",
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
    "default": "the featured product with visible packaging",
}


def _get_form_hint(name: str) -> str:
    """Return a physical-form hint for the product based on keywords in its name."""
    name_lower = name.lower()
    for keyword, hint in PRODUCT_FORM_HINTS.items():
        if keyword != "default" and keyword in name_lower:
            return hint
    return PRODUCT_FORM_HINTS["default"]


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
            "warm accent highlight from the side revealing brand details, "
            "slow deliberate camera push-in"
        ),
        "action": (
            "product commercial: outdoor golden-hour setting with product as the clear hero, "
            "dramatic warm god rays illuminating the product from behind, "
            "product label and design catching reflected golden light, rich warm amber tones, "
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
            "fluid tracking shot at ground level, product identity powerfully present"
        ),
        "payoff": (
            "product commercial: dreamy open-sky sunset landscape with product as the beloved final hero, "
            "ethereal floating light particles surrounding the product, "
            "warm emotional backlighting making product glow, "
            "breathtaking wide composition, brand identity leaving a lasting impression, "
            "magazine-cover perfection"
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
            f"{form_hint} ({safe_name}) as the undisputed hero centered in the commercial frame, "
            f"brand markings and product design clearly illuminated by warm accent light, "
            f"every product detail inviting the viewer to look closer"
        ),
        "action": (
            f"{form_hint} ({safe_name}) as the star of the commercial — positioned mid-frame "
            f"with a golden spotlight creating a beautiful glow around it, "
            f"product label and brand clearly catching reflected light"
        ),
        "reveal": (
            f"{form_hint} ({safe_name}) as the precious jewel of this commercial — "
            f"close detail shot with fine product textures and brand label naturally visible, "
            f"product as the undisputed centerpiece of this luxury still-life"
        ),
        "dramatic": (
            f"{form_hint} ({safe_name}) dominating the low-angle commercial frame as the hero, "
            f"product silhouette and brand powerfully backlit, "
            f"an unmistakable focal point radiating confidence and desirability"
        ),
        "payoff": (
            f"{form_hint} ({safe_name}) as the beloved hero of the commercial finale — "
            f"naturally settled in the scene with a warm highlight, "
            f"brand identity leaving a lasting and unforgettable impression"
        ),
    }
    visibility = product_visibility.get(
        act_focus,
        f"{form_hint} ({safe_name}) as the undisputed star of the commercial frame, accent light"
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

        return [
            ("Act 1", story.get("act1", ""), "setup", prod_name, visual, style),
            ("Act 2", story.get("act2", ""), "action", prod_name, visual, style),
            ("Act 3", story.get("act3", ""), "reveal", prod_name, visual, style),
            ("Act 4", story.get("act4", story.get("act1", "")),
             "dramatic", prod_name, visual, style),
            ("Act 5", story.get("act5", story.get("act2", "")),
             "payoff", prod_name, visual, style),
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

        return [
            ("Act 1", story.get("act1", ""), "setup", prod_name, visual, style),
            ("Act 2", story.get("act2", ""), "action", prod_name, visual, style),
            ("Act 3", story.get("act3", ""), "reveal", prod_name, visual, style),
            ("Act 4", story.get("act4", story.get("act1", "")),
             "dramatic", prod_name, visual, style),
            ("Act 5", story.get("act5", story.get("act2", "")),
             "payoff", prod_name, visual, style),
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

            # Five distinct motion patterns for visual variety across acts
            if clip_index == 0:
                # Clip 1: Slow zoom IN from wide to medium — calm "intro" feel
                zoom_expr = (
                    f"zoompan=z='min(1.0+on*0.003,1.4)'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='ih/2-(ih/zoom/2)'"
                )
            elif clip_index == 1:
                # Clip 2: Gentle pan LEFT to RIGHT — "discovery" sweep, no zoom
                zoom_expr = (
                    f"zoompan=z='1.2'"
                    f":x='(iw-iw/zoom)*on/{total_frames}'"
                    f":y='ih/2-(ih/zoom/2)'"
                )
            elif clip_index == 2:
                # Clip 3: Slow zoom OUT from close to wide — "reveal" effect
                zoom_expr = (
                    f"zoompan=z='if(eq(on,1),1.6,max(zoom-0.006,1.0))'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='ih/2-(ih/zoom/2)'"
                )
            elif clip_index == 3:
                # Clip 4: Diagonal drift top-left to bottom-right — "dramatic" movement
                zoom_expr = (
                    f"zoompan=z='1.25'"
                    f":x='(iw-iw/zoom)*on/{total_frames}'"
                    f":y='(ih-ih/zoom)*on/{total_frames}'"
                )
            else:
                # Clip 5: Very slow zoom IN + subtle upward pan — "finale" intimacy
                zoom_expr = (
                    f"zoompan=z='min(1.0+on*0.004,1.5)'"
                    f":x='iw/2-(iw/zoom/2)'"
                    f":y='max(ih/2-(ih/zoom/2)-on*0.4,0)'"
                )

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
        """Concat clips with crossfade transitions using ffmpeg xfade filter"""
        try:
            fade_duration = 0.5
            clip_duration = 7.0
            offset = clip_duration - fade_duration  # 6.5s

            if len(clips) == 2:
                cmd = [
                    "ffmpeg", "-y",
                    "-i", clips[0], "-i", clips[1],
                    "-filter_complex",
                    f"xfade=transition=fade:duration={fade_duration}:offset={offset}",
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

            # 3 clips: single filter_complex with chained xfade (avoids double re-encode)
            offset2 = clip_duration * 2 - fade_duration * 2  # 13.0s
            cmd = [
                "ffmpeg", "-y",
                "-i", clips[0], "-i", clips[1], "-i", clips[2],
                "-filter_complex",
                (
                    f"[0:v][1:v]xfade=transition=fade:duration={fade_duration}:offset={offset}[v01];"
                    f"[v01][2:v]xfade=transition=fade:duration={fade_duration}:offset={offset2}[outv]"
                ),
                "-map", "[outv]",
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
