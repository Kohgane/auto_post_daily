# -*- coding: utf-8 -*-
"""
Map & Media Embeds Module - Conditional embeds for travel/cafe/movie/music
"""
import os
import json
from typing import Optional, Dict, Any
from pathlib import Path


class MediaEmbedManager:
    """Manages conditional media embeds based on category"""
    
    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "config", "media_rules.json"
            )
        
        self.config = self._load_config(config_path)
        self.map_config = self.config.get("map_embeds", {})
        self.media_config = self.config.get("media_embeds", {})
    
    def _load_config(self, path: str) -> Dict:
        """Load media rules from JSON config"""
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            print(f"[MediaEmbedManager] Failed to load config: {e}")
        
        return {"map_embeds": {}, "media_embeds": {}}
    
    def should_embed_map(self, category: str) -> bool:
        """Check if category should have map embeds"""
        enabled_cats = self.map_config.get("enabled_categories", [])
        return category.lower() in [c.lower() for c in enabled_cats]
    
    def create_google_maps_embed(
        self,
        lat: float,
        lng: float,
        zoom: Optional[int] = None,
        api_key: Optional[str] = None
    ) -> str:
        """
        Create Google Maps embed iframe
        
        Args:
            lat: Latitude
            lng: Longitude
            zoom: Zoom level (optional)
            api_key: Google Maps API key
        
        Returns:
            HTML for Google Maps embed
        """
        if not api_key:
            api_key = os.getenv("GOOGLE_MAPS_API_KEY")
        
        if not api_key:
            print("[MediaEmbedManager] Google Maps API key not found")
            return self.create_maps_fallback_link(lat, lng)
        
        providers = self.map_config.get("providers", {})
        gmaps_config = providers.get("google_maps", {})
        
        if zoom is None:
            zoom = gmaps_config.get("default_zoom", 15)
        
        embed_url = f"https://www.google.com/maps/embed/v1/place?key={api_key}&q={lat},{lng}&zoom={zoom}"
        
        html = f"""
<div class="map-embed" style="margin: 30px 0; border-radius: 8px; overflow: hidden; border: 1px solid #e0e0e0;">
    <iframe 
        width="100%" 
        height="400" 
        frameborder="0" 
        style="border:0"
        src="{embed_url}"
        allowfullscreen
        loading="lazy"
        referrerpolicy="no-referrer-when-downgrade">
    </iframe>
</div>
"""
        return html
    
    def create_naver_map_link(
        self,
        lat: float,
        lng: float,
        name: Optional[str] = None
    ) -> str:
        """
        Create Naver Map link
        
        Args:
            lat: Latitude
            lng: Longitude
            name: Location name
        
        Returns:
            HTML for Naver Map link
        """
        providers = self.map_config.get("providers", {})
        naver_config = providers.get("naver_maps", {})
        zoom = naver_config.get("default_zoom", 16)
        
        url = f"https://map.naver.com/v5/?c={lng},{lat},{zoom},0,0,0,dh"
        
        display_name = name if name else "Location"
        
        html = f"""
<p style="margin: 15px 0;">
    <a href="{url}" target="_blank" rel="noopener noreferrer" style="display: inline-flex; align-items: center; padding: 10px 20px; background: #03C75A; color: white; text-decoration: none; border-radius: 5px; font-weight: bold;">
        🗺️ View on Naver Map: {display_name}
    </a>
</p>
"""
        return html
    
    def create_maps_fallback_link(self, lat: float, lng: float) -> str:
        """Create fallback Google Maps link when API key not available"""
        url = f"https://www.google.com/maps?q={lat},{lng}"
        
        html = f"""
<p style="margin: 15px 0;">
    <a href="{url}" target="_blank" rel="noopener noreferrer" style="display: inline-flex; align-items: center; padding: 10px 20px; background: #4285F4; color: white; text-decoration: none; border-radius: 5px; font-weight: bold;">
        🗺️ View on Google Maps
    </a>
</p>
"""
        return html
    
    def create_travel_info_box(
        self,
        address: Optional[str] = None,
        hours: Optional[str] = None,
        tips: Optional[str] = None,
        transport: Optional[str] = None
    ) -> str:
        """
        Create travel information box
        
        Args:
            address: Address string
            hours: Operating hours
            tips: Travel tips
            transport: Transportation info
        
        Returns:
            HTML for info box
        """
        html = """
<div class="travel-info-box" style="margin: 30px 0; padding: 20px; background: #fff3e0; border-left: 4px solid #ff9800; border-radius: 5px;">
    <h3 style="margin-top: 0; color: #e65100;">ℹ️ Essential Information</h3>
"""
        
        if address:
            html += f"""    <p style="margin: 10px 0;">
        <strong>📍 Address:</strong> {address}
    </p>
"""
        
        if hours:
            html += f"""    <p style="margin: 10px 0;">
        <strong>🕐 Hours:</strong> {hours}
    </p>
"""
        
        if transport:
            html += f"""    <p style="margin: 10px 0;">
        <strong>🚇 Getting There:</strong> {transport}
    </p>
"""
        
        if tips:
            html += f"""    <p style="margin: 10px 0;">
        <strong>💡 Tips:</strong> {tips}
    </p>
"""
        
        html += "</div>\n"
        return html
    
    def create_cafe_info_box(
        self,
        address: Optional[str] = None,
        hours: Optional[str] = None,
        menu_highlights: Optional[str] = None,
        wifi: bool = True
    ) -> str:
        """
        Create cafe information box
        
        Args:
            address: Address string
            hours: Operating hours
            menu_highlights: Menu highlights
            wifi: Has WiFi
        
        Returns:
            HTML for cafe info box
        """
        html = """
<div class="cafe-info-box" style="margin: 30px 0; padding: 20px; background: #f3e5f5; border-left: 4px solid #9c27b0; border-radius: 5px;">
    <h3 style="margin-top: 0; color: #6a1b9a;">☕ Cafe Information</h3>
"""
        
        if address:
            html += f"""    <p style="margin: 10px 0;">
        <strong>📍 Location:</strong> {address}
    </p>
"""
        
        if hours:
            html += f"""    <p style="margin: 10px 0;">
        <strong>🕐 Hours:</strong> {hours}
    </p>
"""
        
        if menu_highlights:
            html += f"""    <p style="margin: 10px 0;">
        <strong>🍰 Must Try:</strong> {menu_highlights}
    </p>
"""
        
        wifi_text = "✅ Available" if wifi else "❌ Not Available"
        html += f"""    <p style="margin: 10px 0;">
        <strong>📶 WiFi:</strong> {wifi_text}
    </p>
"""
        
        html += "</div>\n"
        return html
    
    def create_youtube_embed(
        self,
        video_id: str,
        title: Optional[str] = None,
        autoplay: bool = False
    ) -> str:
        """
        Create YouTube embed iframe
        
        Args:
            video_id: YouTube video ID
            title: Video title
            autoplay: Auto-play video
        
        Returns:
            HTML for YouTube embed
        """
        autoplay_param = "1" if autoplay else "0"
        
        html = f"""
<div class="video-embed" style="margin: 30px 0; position: relative; padding-bottom: 56.25%; height: 0; overflow: hidden; border-radius: 8px;">
    <iframe 
        style="position: absolute; top: 0; left: 0; width: 100%; height: 100%;"
        src="https://www.youtube.com/embed/{video_id}?autoplay={autoplay_param}&rel=0"
        title="{title or 'Video'}"
        frameborder="0"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
        allowfullscreen
        loading="lazy">
    </iframe>
</div>
"""
        return html
    
    def create_tmdb_movie_card(
        self,
        movie_data: Dict[str, Any],
        api_key: Optional[str] = None
    ) -> str:
        """
        Create TMDB movie information card
        
        Args:
            movie_data: Movie data from TMDB API
            api_key: TMDB API key
        
        Returns:
            HTML for movie card
        """
        title = movie_data.get("title", "Unknown")
        overview = movie_data.get("overview", "")
        poster_path = movie_data.get("poster_path")
        vote_average = movie_data.get("vote_average", 0)
        release_date = movie_data.get("release_date", "")
        
        poster_url = ""
        if poster_path:
            poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}"
        
        html = f"""
<div class="movie-card" style="margin: 30px 0; padding: 20px; background: #f8f9fa; border-radius: 8px; display: flex; gap: 20px;">
"""
        
        if poster_url:
            html += f"""    <div class="movie-poster" style="flex-shrink: 0;">
        <img src="{poster_url}" alt="{title}" style="width: 200px; border-radius: 8px;">
    </div>
"""
        
        html += f"""    <div class="movie-info" style="flex: 1;">
        <h3 style="margin-top: 0; color: #333;">{title}</h3>
        <p style="color: #666; margin: 10px 0;">
            <strong>Release Date:</strong> {release_date}
        </p>
        <p style="color: #666; margin: 10px 0;">
            <strong>Rating:</strong> ⭐ {vote_average}/10
        </p>
        <p style="margin: 15px 0; line-height: 1.6;">
            {overview}
        </p>
    </div>
</div>
"""
        return html


# Singleton instance
_media_manager_instance = None


def get_media_manager() -> MediaEmbedManager:
    """Get or create singleton media embed manager"""
    global _media_manager_instance
    if _media_manager_instance is None:
        _media_manager_instance = MediaEmbedManager()
    return _media_manager_instance
