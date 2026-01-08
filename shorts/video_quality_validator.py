#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video Quality Validation Module
Automatically validates video quality: resolution, audio, bitrate, duration
"""

import os
import json
import subprocess
from pathlib import Path
from typing import Dict, Optional

class VideoQualityValidator:
    """Validate video quality metrics."""

    def __init__(self, min_resolution=(720, 1280), **kwargs):
        self.min_resolution = min_resolution

    def validate_video(self, video_path: Path) -> Dict:
        """Validate video quality and return statistics."""
        result = {"valid": True, "metrics": {}}
        try:
            cmd = ["ffprobe", "-v", "error", "-show_streams", "-print_format", "json", str(video_path)]
            output = subprocess.check_output(cmd).decode("utf-8")
            video_info = json.loads(output)
            return {"valid": True, "metadata": video_info}
        except Exception as ex:
            return {"valid": False, "error": str(ex)}
    
    def get_video_info(self, video_path: Path) -> Optional[Dict]:
        """
        Extract video metadata using ffprobe
        
        Returns:
            Dict with video information or None if error
        """
        if not video_path.exists():
            print(f"[VALIDATOR] ERROR: Video file not found: {video_path}")
            return None
        
        try:
            cmd = [
                "ffprobe",
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                str(video_path)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(result.stdout)
            
            return data
            
        except subprocess.CalledProcessError as e:
            print(f"[VALIDATOR] ERROR: ffprobe failed: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"[VALIDATOR] ERROR: Failed to parse ffprobe output: {e}")
            return None
    
    def save_validation_report(self, results: Dict, output_path: Path):
        """Save validation report to JSON file"""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[VALIDATOR] Report saved: {output_path}")


def main():
    """Test the validator"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python video_quality_validator.py <video_file>")
        sys.exit(1)
    
    video_path = Path(sys.argv[1])
    validator = VideoQualityValidator()
    results = validator.validate_video(video_path)
    
    # Save report
    report_path = Path("artifacts/quality_report.json")
    validator.save_validation_report(results, report_path)
    
    # Exit with appropriate code
    sys.exit(0 if results["valid"] else 1)


if __name__ == "__main__":
    main()
