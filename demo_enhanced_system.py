#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Comprehensive demo for enhanced content generation system.
Generates real blog posts with rich content for multiple categories.
"""
import os
import sys
import logging
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


# Rich mock data for different categories
DEMO_DATA = {
    "phone": [
        {
            "title": "iPhone 15 Pro Review: Titanium Design and USB-C Finally Arrive",
            "text": """Apple's iPhone 15 Pro represents a significant evolution in the company's flagship lineup. The most immediately noticeable change is the titanium frame, which replaces the stainless steel used in previous Pro models. This change results in a lighter device that feels more comfortable during extended use. The brushed titanium finish also provides better grip compared to the glossy stainless steel.

The new A17 Pro chip, built on a 3-nanometer process, delivers impressive performance improvements. Gaming performance in particular sees substantial gains, with ray tracing now supported for more realistic graphics. The chip also enables ProRes video recording at 4K 60fps directly to external storage via the new USB-C port.

Speaking of USB-C, this long-awaited transition brings several benefits. Data transfer speeds are significantly faster, particularly when paired with external SSDs. The port also supports DisplayPort output, allowing users to connect their iPhone directly to external displays.

The camera system receives several upgrades. The main 48MP sensor now uses a new coating that reduces lens flare. The telephoto lens gains a 5x optical zoom on the Pro Max model, providing more versatility for distant subjects. Computational photography improvements mean better low-light performance and more natural-looking portraits.

Battery life remains solid, with the Pro model easily lasting a full day of typical use. The Pro Max can stretch to nearly two days with lighter usage. Fast charging via USB-C reaches 27W, slightly faster than the previous Lightning implementation.

The new Action button replaces the mute switch, offering customizable functionality. Users can program it to launch apps, trigger shortcuts, or activate specific features like the camera or flashlight. This customization adds meaningful utility to the device.

Overall, the iPhone 15 Pro justifies its premium with meaningful hardware improvements and thoughtful feature additions. The titanium design, improved cameras, and USB-C connectivity make this a worthy upgrade for those seeking the best iPhone experience.""",
            "url": "https://arstechnica.com/gadgets/2023/09/iphone-15-pro-review/",
            "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/09/iphone-15-pro-titanium.jpg",
            "source_name": "Ars Technica"
        },
        {
            "title": "Google Pixel 8 Pro: AI Takes Center Stage in Google's Latest Flagship",
            "text": """Google's Pixel 8 Pro doubles down on artificial intelligence as its defining feature. The new Tensor G3 chip powers an impressive array of AI-driven capabilities that set this phone apart from competitors. These features go beyond simple gimmicks to provide genuine utility in everyday use.

The camera system benefits most from AI integration. Magic Eraser, previously available, now works faster and more accurately. Best Take is a new feature that uses AI to combine multiple photos, ensuring everyone has their eyes open and is looking at the camera. This proves particularly useful for group photos where getting everyone to look perfect in a single shot is nearly impossible.

Night Sight continues to impress with improved low-light performance. The AI processing now better preserves detail while reducing noise. Portrait mode gains new capabilities with more accurate edge detection and better background blur rendering that looks natural rather than artificial.

The 6.7-inch LTPO display adapts its refresh rate dynamically between 1Hz and 120Hz, conserving battery while maintaining smooth scrolling. Peak brightness reaches 2400 nits, making outdoor visibility excellent even in direct sunlight. The flat display design feels modern and avoids accidental edge touches.

Google's commitment to software support stands out with seven years of updates promised. This longevity means the Pixel 8 Pro will receive Android updates through 2030, an industry-leading timeframe that provides excellent value retention.

Face unlock works reliably in various lighting conditions, including complete darkness. The ultrasonic fingerprint sensor under the display responds quickly and accurately. Both biometric options provide secure authentication without frustration.

Call Screen uses AI to answer spam calls automatically, transcribing the conversation so you can decide whether to pick up. This feature effectively eliminates robocall annoyance without missing legitimate calls from unknown numbers.

Battery life meets expectations for a flagship, comfortably lasting a full day with moderate to heavy use. The 5000mAh battery charges relatively quickly via 30W wired charging or 23W wireless charging. Reverse wireless charging allows you to top up accessories like earbuds.

The Pixel 8 Pro represents Google's most mature smartphone effort, combining refined hardware with genuinely useful AI features that enhance rather than distract from the core smartphone experience.""",
            "url": "https://arstechnica.com/gadgets/2023/10/pixel-8-pro-review/",
            "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/10/pixel-8-pro-obsidian.jpg",
            "source_name": "Ars Technica"
        },
        {
            "title": "Samsung Galaxy S24 Ultra Rumors: Titanium and AI Features Expected",
            "text": """Samsung's upcoming Galaxy S24 Ultra appears poised to make significant upgrades based on recent leaks and rumors. The device is expected to launch in January 2024 during Samsung's traditional Unpacked event, continuing the early-year flagship release schedule.

The most significant hardware change rumored is a switch to titanium for the frame, following Apple's lead with the iPhone 15 Pro. This material change should reduce weight while maintaining durability. Leaked renders show a flatter design with less curved edges, addressing complaints about accidental touches on current models.

The Snapdragon 8 Gen 3 processor will likely power all Galaxy S24 Ultra units globally, ending Samsung's practice of using its Exynos chips in some markets. This change addresses performance and efficiency concerns that have plagued Exynos-powered Samsung flagships in recent years.

Camera improvements focus on software and processing rather than hardware overhauls. The 200MP main sensor carries over from the S23 Ultra but gains improved AI processing for better dynamic range and noise reduction. The periscope telephoto lens may receive upgrades to its optical image stabilization system.

Samsung is reportedly partnering with Google to integrate more AI features throughout the software experience. These features could include advanced photo editing, real-time translation, and smart assistant capabilities that leverage on-device processing for privacy and speed.

The integrated S Pen returns with rumored improvements to latency, making handwriting feel even more natural. Samsung continues to be the only major flagship manufacturer offering stylus integration, giving the Ultra series a unique selling point.

Battery capacity might increase slightly to 5500mAh, though charging speeds will likely remain at 45W wired and 15W wireless. Samsung has been conservative with charging speeds compared to Chinese competitors, prioritizing battery longevity over charging convenience.

Display specifications are expected to remain similar, with a 6.8-inch Dynamic AMOLED panel offering a 120Hz adaptive refresh rate. Peak brightness might see improvements for better outdoor visibility. The flat display design should make screen protectors easier to apply and more affordable.

Pricing is expected to remain consistent with previous Ultra models, starting around $1200. Pre-order incentives typically include trade-in bonuses and free storage upgrades, making the effective price more competitive.

The Galaxy S24 Ultra looks to refine rather than revolutionize Samsung's flagship formula, addressing specific pain points while maintaining the features that make the Ultra series popular among power users.""",
            "url": "https://arstechnica.com/gadgets/2023/12/galaxy-s24-ultra-leaks/",
            "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/12/galaxy-s24-render.jpg",
            "source_name": "Ars Technica"
        }
    ],
    "tech": [
        {
            "title": "Framework Laptop 16: The Modular Gaming Laptop Revolution",
            "text": """Framework's Laptop 16 extends the company's modular design philosophy to gaming laptops. The system allows users to upgrade components including the GPU, making it potentially the most repairable and upgradeable gaming laptop ever created. This approach challenges the industry norm of disposable laptops that become obsolete within a few years.

The modular GPU system uses a proprietary connector but Framework has published specifications for third parties to create their own modules. Launch configurations include AMD Radeon RX 7700S graphics, providing solid 1080p gaming performance. Future GPU upgrades promise to extend the laptop's useful life significantly.

The keyboard features a modular input deck where users can customize the layout. RGB backlighting provides adequate illumination without being garish. Key travel feels comfortable for extended typing sessions. The spacious deck accommodates a full number pad on one configuration.

Display options include a 165Hz 1440p panel well-suited for gaming. Color accuracy meets standards for content creation work, making this a genuinely versatile machine. The 16-inch screen provides ample workspace without making the laptop unwieldy.

Thermal management impresses given the modular design constraints. The cooling system handles sustained loads without throttling, though fan noise becomes noticeable under heavy load. Performance profiles allow users to balance noise, heat, and performance based on their current needs.

Battery life naturally suffers compared to ultraportables but remains adequate for a gaming laptop. Four to five hours of light productivity work is achievable with the dGPU disabled. Gaming while unplugged quickly drains the battery, as expected for this class of device.

The Framework Laptop 16 proves that gaming laptops can embrace repairability and upgradability without compromising performance. While premium priced, the potential longevity justifies the investment for users who value sustainability and flexibility.""",
            "url": "https://arstechnica.com/gadgets/2023/11/framework-laptop-16-review/",
            "og_image": "https://cdn.arstechnica.net/wp-content/uploads/2023/11/framework-16-modular.jpg",
            "source_name": "Ars Technica"
        }
    ]
}


def generate_demo_post(category: str, output_dir: str = "/tmp/demo_posts"):
    """Generate a demo blog post for the specified category."""
    logger.info("=" * 80)
    logger.info(f"Generating demo post for category: {category}")
    logger.info("=" * 80)
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Get demo data
    crawled_data = DEMO_DATA.get(category, DEMO_DATA["tech"])
    
    # Use the content generator
    from content.generators import build_post
    
    result = build_post(
        category=category,
        cfg={"post_url": f"https://example.com/posts/{category}-demo"}
    )
    
    # Save HTML
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{category}_{timestamp}.html"
    filepath = os.path.join(output_dir, filename)
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(result["html"])
    
    logger.info(f"\n✓ Demo post saved to: {filepath}")
    logger.info(f"\nPost Statistics:")
    for key, value in result.get("stats", {}).items():
        logger.info(f"  {key}: {value}")
    
    return filepath, result


def main():
    """Generate demo posts for multiple categories."""
    logger.info("Starting comprehensive demo generation...\n")
    
    categories = ["phone", "tech"]
    results = {}
    
    for category in categories:
        try:
            filepath, result = generate_demo_post(category)
            results[category] = {
                "filepath": filepath,
                "title": result["title"],
                "stats": result.get("stats", {})
            }
        except Exception as e:
            logger.error(f"Failed to generate {category} post: {e}", exc_info=True)
            continue
    
    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("DEMO GENERATION COMPLETE")
    logger.info("=" * 80)
    
    for category, data in results.items():
        logger.info(f"\n{category.upper()}:")
        logger.info(f"  File: {data['filepath']}")
        logger.info(f"  Title: {data['title']}")
        logger.info(f"  Stats:")
        for key, value in data['stats'].items():
            logger.info(f"    {key}: {value}")
    
    logger.info(f"\n✓ Generated {len(results)} demo posts")
    logger.info(f"✓ View posts at: /tmp/demo_posts/")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
