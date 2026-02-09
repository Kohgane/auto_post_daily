#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kling AI 2.6 API Client
Supports text-to-video with native audio generation
"""

import os
import time
import logging
import jwt
import requests
from typing import Optional, Dict, Any
from pathlib import Path
from datetime import datetime, timedelta

logger = logging.getLogger("kling_client")


class KlingAIClient: 
    """Kling AI 2.6 Video Generation Client"""
    
    BASE_URL = "https://api.klingai.com/v1"
    
    def __init__(
        self,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None
    ):
        self.access_key = access_key or os.getenv("KLINGAI_ACCESS_KEY")
        self.secret_key = secret_key or os.getenv("KLINGAI_SECRET_KEY")
        
        if not self. access_key or not self.secret_key:
            raise ValueError("KLINGAI_ACCESS_KEY and KLINGAI_SECRET_KEY are required")
        
        self._token = None
        self._token_expires = None
    
    def _get_token(self) -> str:
        """Generate JWT token for authentication"""
        now = datetime.utcnow()
        
        # Return cached token if still valid
        if self._token and self._token_expires and now < self._token_expires:
            return self._token
        
        # Generate new token
        payload = {
            "iss": self.access_key,
            "exp": int((now + timedelta(hours=1)).timestamp()),
            "nbf": int((now - timedelta(seconds=5)).timestamp())
        }
        
        self._token = jwt. encode(payload, self.secret_key, algorithm="HS256")
        self._token_expires = now + timedelta(minutes=55)  # Refresh early
        
        return self._token
    
    @property
    def headers(self) -> Dict[str, str]: 
        return {
            "Authorization": f"Bearer {self._get_token()}",
            "Content-Type": "application/json"
        }
    
    def generate_video(
        self,
        prompt: str,
        model:  str = "kling-v2-6",  # Latest version
        duration:  str = "10",  # "5" or "10" seconds
        aspect_ratio: str = "9:16",  # Shorts format
        mode: str = "pro",  # "standard" or "pro"
        with_audio: bool = True,
        negative_prompt: Optional[str] = None,
        cfg_scale: float = 0.5,  # Creativity (0-1)
        camera_control: Optional[Dict] = None
    ) -> Dict[str, Any]: 
        """
        Generate video from text prompt using Kling 2.6
        
        Args: 
            prompt: Detailed video description
            model:  kling-v2-6, kling-v1-6, etc.
            duration: "5" or "10" seconds
            aspect_ratio: "16:9", "9:16", "1:1"
            mode: "standard" (faster) or "pro" (higher quality)
            with_audio: Enable native audio generation (2.6 feature)
            negative_prompt: What to avoid
            cfg_scale:  Creativity level (0=creative, 1=accurate)
            camera_control: Optional camera movement settings
            
        Returns:
            Task info with task_id
        """
        logger.info(f"[KLING] Generating video with {model} ({mode} mode)")
        logger.info(f"[KLING] Prompt: {prompt[:100]}...")
        
        payload = {
            "model_name": model,
            "prompt": prompt,
            "duration": duration,
            "aspect_ratio":  aspect_ratio,
            "mode": mode,
            "cfg_scale": cfg_scale
        }
        
        # Kling 2.6 native audio feature
        if with_audio and "v2-6" in model:
            payload["with_audio"] = True
        
        if negative_prompt:
            payload["negative_prompt"] = negative_prompt
        
        if camera_control:
            payload["camera_control"] = camera_control
        
        try: 
            response = requests.post(
                f"{self.BASE_URL}/videos/text2video",
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            result = response. json()
            
            task_id = result. get("data", {}).get("task_id")
            logger.info(f"[KLING] Task created: {task_id}")
            return result
            
        except requests.exceptions.RequestException as e: 
            logger.error(f"[KLING] API error: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"[KLING] Response:  {e.response. text}")
            raise
    
    def check_status(self, task_id:  str) -> Dict[str, Any]: 
        """Check video generation task status"""
        try:
            response = requests.get(
                f"{self.BASE_URL}/videos/text2video/{task_id}",
                headers=self.headers,
                timeout=30
            )
            response. raise_for_status()
            return response.json()
        except requests.exceptions. RequestException as e: 
            logger.error(f"[KLING] Status check error:  {e}")
            raise
    
    def wait_for_completion(
        self,
        task_id: str,
        max_wait:  int = 900,  # 15 minutes (Kling can be slower)
        poll_interval: int = 15
    ) -> Dict[str, Any]: 
        """Wait for video generation to complete"""
        logger.info(f"[KLING] Waiting for task {task_id}...")
        start_time = time. time()
        
        while time.time() - start_time < max_wait: 
            result = self.check_status(task_id)
            data = result.get("data", {})
            status = data.get("task_status", "unknown")
            
            logger.info(f"[KLING] Status: {status} ({int(time.time() - start_time)}s elapsed)")
            
            if status == "succeed":
                videos = data.get("task_result", {}).get("videos", [])
                if videos:
                    video_url = videos[0].get("url")
                    logger.info(f"[KLING] Video ready: {video_url[: 50]}...")
                    return {"status": "completed", "video_url": video_url, "data": data}
                raise Exception("No videos in result")
                
            elif status == "failed":
                error = data.get("task_status_msg", "Unknown error")
                logger.error(f"[KLING] Generation failed: {error}")
                raise Exception(f"Video generation failed: {error}")
            
            time.sleep(poll_interval)
        
        raise TimeoutError(f"Video generation timed out after {max_wait}s")
    
    def download_video(self, video_url: str, output_path:  str) -> str:
        """Download generated video"""
        logger.info(f"[KLING] Downloading video to {output_path}...")
        
        try:
            response = requests.get(video_url, timeout=180, stream=True)
            response.raise_for_status()
            
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f. write(chunk)
            
            logger.info(f"[KLING] Video saved:  {output_path}")
            return output_path
            
        except requests.exceptions. RequestException as e: 
            logger.error(f"[KLING] Download error: {e}")
            raise
    
    def generate_and_download(
        self,
        prompt: str,
        output_path: str,
        **kwargs
    ) -> str:
        """Complete workflow: generate and download video"""
        result = self.generate_video(prompt, **kwargs)
        task_id = result. get("data", {}).get("task_id")
        
        if not task_id: 
            raise Exception("No task_id in response")
        
        final_result = self. wait_for_completion(task_id)
        video_url = final_result. get("video_url")
        
        if not video_url:
            raise Exception("No video_url in completed task")
        
        return self.download_video(video_url, output_path)
    
    def image_to_video(
        self,
        image_url: str,
        prompt: str,
        output_path:  str,
        duration: str = "5",
        mode: str = "pro",
        **kwargs
    ) -> str:
        """Generate video from image"""
        logger.info(f"[KLING] Image-to-video generation...")
        
        payload = {
            "model_name": "kling-v2-6",
            "image":  image_url,  # Must be a URL
            "prompt": prompt,
            "duration": duration,
            "mode":  mode,
            **kwargs
        }
        
        response = requests.post(
            f"{self.BASE_URL}/videos/image2video",
            headers=self.headers,
            json=payload,
            timeout=60
        )
        response.raise_for_status()
        result = response.json()
        
        task_id = result.get("data", {}).get("task_id")
        if not task_id:
            raise Exception("No task_id in response")
        
        # Wait and download (using text2video status endpoint pattern)
        final_result = self.wait_for_completion(task_id)
        return self.download_video(final_result["video_url"], output_path)


def test_kling_client():
    """Quick test of Kling AI client"""
    client = KlingAIClient()
    
    test_prompt = """
    A premium wireless earbuds case opens elegantly, revealing glowing earbuds. 
    Soft ambient lighting, luxury product photography style.
    Slow motion, cinematic depth of field.  Modern tech aesthetic.
    """
    
    try:
        video_path = client.generate_and_download(
            prompt=test_prompt,
            output_path="out/test_kling.mp4",
            duration="5",
            aspect_ratio="9:16",
            mode="pro",
            with_audio=True
        )
        print(f"[TEST] Success! Video at: {video_path}")
    except Exception as e:
        print(f"[TEST] Failed: {e}")


if __name__ == "__main__": 
    test_kling_client()
