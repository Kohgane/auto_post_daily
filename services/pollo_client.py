#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pollo AI API Client
Supports text-to-video and image-to-video generation
Docs: https://docs.pollo.ai/
"""

import os
import time
import logging
import requests
from typing import Optional, Dict, Any
from pathlib import Path

logger = logging.getLogger("pollo_client")


class PolloAIClient:
    """Pollo AI Video Generation Client"""
    
    BASE_URL = "https://api.pollo.ai/v1"
    
    def __init__(self, api_key:  Optional[str] = None):
        self.api_key = api_key or os.getenv("POLLO_API_KEY")
        if not self.api_key:
            raise ValueError("POLLO_API_KEY is required")
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def generate_video(
        self,
        prompt: str,
        model: str = "kling-2. 6",
        duration: int = 10,
        aspect_ratio: str = "9:16",  # Shorts format
        resolution: str = "1080p",
        audio:  bool = True,
        style: Optional[str] = None,
        negative_prompt: Optional[str] = None
    ) -> Dict[str, Any]: 
        """
        Generate video from text prompt
        
        Args: 
            prompt:  Detailed text description for video
            model: AI model to use (kling-2.6, runway-gen3, veo-3, pollo-2.5, etc.)
            duration: Video duration in seconds (5-30)
            aspect_ratio: Video aspect ratio (9:16 for Shorts, 16:9 for landscape)
            resolution:  Output resolution (1080p, 4K)
            audio: Enable native audio generation
            style: Optional style preset (cinematic, realistic, anime, etc.)
            negative_prompt: What to avoid in the video
            
        Returns: 
            Dict with task_id and status
        """
        logger.info(f"[POLLO] Generating video with model: {model}")
        logger.info(f"[POLLO] Prompt: {prompt[: 100]}...")
        
        payload = {
            "prompt": prompt,
            "model": model,
            "duration": duration,
            "aspect_ratio":  aspect_ratio,
            "resolution": resolution,
            "audio": audio
        }
        
        if style: 
            payload["style"] = style
        if negative_prompt: 
            payload["negative_prompt"] = negative_prompt
        
        try:
            response = requests.post(
                f"{self. BASE_URL}/video/generate",
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"[POLLO] Task created: {result. get('task_id', 'unknown')}")
            return result
            
        except requests.exceptions.RequestException as e: 
            logger.error(f"[POLLO] API error: {e}")
            raise
    
    def check_status(self, task_id: str) -> Dict[str, Any]:
        """Check video generation task status"""
        try:
            response = requests.get(
                f"{self. BASE_URL}/video/status/{task_id}",
                headers=self.headers,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests. exceptions.RequestException as e:
            logger.error(f"[POLLO] Status check error: {e}")
            raise
    
    def wait_for_completion(
        self,
        task_id: str,
        max_wait: int = 600,  # 10 minutes max
        poll_interval: int = 10
    ) -> Dict[str, Any]:
        """
        Wait for video generation to complete
        
        Args:
            task_id: Task ID from generate_video
            max_wait: Maximum wait time in seconds
            poll_interval:  Seconds between status checks
            
        Returns:
            Final task result with video URL
        """
        logger.info(f"[POLLO] Waiting for task {task_id}...")
        start_time = time. time()
        
        while time.time() - start_time < max_wait: 
            status = self.check_status(task_id)
            state = status.get("status", "unknown")
            
            logger.info(f"[POLLO] Status: {state} ({int(time.time() - start_time)}s elapsed)")
            
            if state == "completed":
                logger.info(f"[POLLO] Video ready:  {status.get('video_url', 'N/A')}")
                return status
            elif state in ["failed", "error"]:
                error_msg = status. get("error", "Unknown error")
                logger.error(f"[POLLO] Generation failed: {error_msg}")
                raise Exception(f"Video generation failed: {error_msg}")
            
            time.sleep(poll_interval)
        
        raise TimeoutError(f"Video generation timed out after {max_wait}s")
    
    def download_video(self, video_url: str, output_path:  str) -> str:
        """Download generated video to local file"""
        logger.info(f"[POLLO] Downloading video to {output_path}...")
        
        try:
            response = requests.get(video_url, timeout=120, stream=True)
            response.raise_for_status()
            
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.info(f"[POLLO] Video saved:  {output_path}")
            return output_path
            
        except requests.exceptions. RequestException as e: 
            logger.error(f"[POLLO] Download error: {e}")
            raise
    
    def generate_and_download(
        self,
        prompt: str,
        output_path: str,
        **kwargs
    ) -> str:
        """
        Complete workflow: generate video and download
        
        Args:
            prompt: Text description
            output_path: Where to save the video
            **kwargs: Additional args for generate_video
            
        Returns: 
            Path to downloaded video file
        """
        # Start generation
        result = self.generate_video(prompt, **kwargs)
        task_id = result. get("task_id")
        
        if not task_id: 
            raise Exception("No task_id in response")
        
        # Wait for completion
        final_result = self.wait_for_completion(task_id)
        video_url = final_result.get("video_url")
        
        if not video_url:
            raise Exception("No video_url in completed task")
        
        # Download
        return self.download_video(video_url, output_path)
    
    def image_to_video(
        self,
        image_path: str,
        prompt: str,
        output_path: str,
        model: str = "kling-2.6",
        duration: int = 5,
        **kwargs
    ) -> str:
        """
        Generate video from image
        
        Args: 
            image_path:  Path to input image
            prompt: Motion/action description
            output_path: Where to save output video
            model: AI model to use
            duration: Video duration
            
        Returns:
            Path to generated video
        """
        logger.info(f"[POLLO] Image-to-video:  {image_path}")
        
        # Upload image first
        with open(image_path, 'rb') as f:
            files = {'image':  f}
            data = {
                'prompt': prompt,
                'model': model,
                'duration': duration,
                **kwargs
            }
            
            response = requests.post(
                f"{self. BASE_URL}/video/image-to-video",
                headers={"Authorization": f"Bearer {self. api_key}"},
                files=files,
                data=data,
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
        
        task_id = result. get("task_id")
        if not task_id: 
            raise Exception("No task_id in response")
        
        final_result = self. wait_for_completion(task_id)
        video_url = final_result. get("video_url")
        
        return self.download_video(video_url, output_path)


# Available models for reference
POLLO_MODELS = {
    "budget": ["pollo-2.0", "pollo-2.5"],
    "standard": ["kling-1.6", "pixverse-v4", "wanx-v1"],
    "premium":  ["kling-2.6", "runway-gen3", "veo-3", "luma-ray2"],
    "ultra": ["sora-2-pro"]  # Most expensive but highest quality
}


def test_pollo_client():
    """Quick test of Pollo AI client"""
    client = PolloAIClient()
    
    test_prompt = """
    A sleek smartwatch floating in space with holographic health data 
    orbiting around it.  Cinematic lighting, futuristic tech aesthetic. 
    Camera slowly rotates around the product.  4K quality. 
    """
    
    try:
        video_path = client.generate_and_download(
            prompt=test_prompt,
            output_path="out/test_pollo.mp4",
            model="kling-2.6",
            duration=5,
            aspect_ratio="9:16"
        )
        print(f"[TEST] Success! Video at: {video_path}")
    except Exception as e: 
        print(f"[TEST] Failed: {e}")


if __name__ == "__main__": 
    test_pollo_client()
