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
    """Validate video quality metrics"""
    
    def __init__(self, min_resolution: tuple = (720, 1280),
                 min_bitrate_kbps: int = 1000,
                 min_audio_bitrate_kbps: int = 96,
                 min_duration: float = 10.0):
        self.min_resolution = min_resolution
        self.min_bitrate_kbps = min_bitrate_kbps
        self.min_audio_bitrate_kbps = min_audio_bitrate_kbps
        self.min_duration = min_duration
    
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
    
    def validate_video(self, video_path: Path) -> Dict[str, any]:
        """
        Comprehensive video quality validation
        
        Returns:
            Dict with validation results and detailed metrics
        """
        print(f"[VALIDATOR] Validating video: {video_path}")
        
        results = {
            "valid": False,
            "video_path": str(video_path),
            "errors": [],
            "warnings": [],
            "metrics": {}
        }
        
        # Get video info
        info = self.get_video_info(video_path)
        if not info:
            results["errors"].append("Failed to read video metadata")
            return results
        
        # Extract streams
        video_stream = None
        audio_stream = None
        
        for stream in info.get("streams", []):
            if stream.get("codec_type") == "video" and not video_stream:
                video_stream = stream
            elif stream.get("codec_type") == "audio" and not audio_stream:
                audio_stream = stream
        
        # Validate video stream
        if not video_stream:
            results["errors"].append("No video stream found")
            return results
        
        # Check resolution
        width = int(video_stream.get("width", 0))
        height = int(video_stream.get("height", 0))
        results["metrics"]["resolution"] = f"{width}x{height}"
        
        if width < self.min_resolution[0] or height < self.min_resolution[1]:
            results["errors"].append(
                f"Resolution {width}x{height} below minimum {self.min_resolution[0]}x{self.min_resolution[1]}"
            )
        
        # Check duration
        duration = float(info.get("format", {}).get("duration", 0))
        results["metrics"]["duration"] = f"{duration:.2f}s"
        
        if duration < self.min_duration:
            results["errors"].append(
                f"Duration {duration:.2f}s below minimum {self.min_duration}s"
            )
        
        # Check video bitrate
        bit_rate = int(info.get("format", {}).get("bit_rate", 0)) // 1000  # Convert to kbps
        results["metrics"]["bitrate"] = f"{bit_rate} kbps"
        
        if bit_rate < self.min_bitrate_kbps:
            results["warnings"].append(
                f"Bitrate {bit_rate} kbps below recommended {self.min_bitrate_kbps} kbps"
            )
        
        # Check codec
        codec = video_stream.get("codec_name", "unknown")
        results["metrics"]["video_codec"] = codec
        
        if codec not in ["h264", "hevc", "vp9"]:
            results["warnings"].append(f"Unusual video codec: {codec}")
        
        # Check frame rate
        fps_str = video_stream.get("r_frame_rate", "0/1")
        try:
            num, den = map(int, fps_str.split("/"))
            fps = num / den if den > 0 else 0
            results["metrics"]["fps"] = f"{fps:.2f}"
            
            if fps < 24:
                results["warnings"].append(f"Low frame rate: {fps:.2f} fps")
        except:
            results["warnings"].append("Could not determine frame rate")
        
        # Validate audio stream
        if not audio_stream:
            results["warnings"].append("No audio stream found")
        else:
            audio_codec = audio_stream.get("codec_name", "unknown")
            results["metrics"]["audio_codec"] = audio_codec
            
            # Check audio bitrate
            audio_bit_rate = int(audio_stream.get("bit_rate", 0)) // 1000
            results["metrics"]["audio_bitrate"] = f"{audio_bit_rate} kbps"
            
            if audio_bit_rate < self.min_audio_bitrate_kbps:
                results["warnings"].append(
                    f"Audio bitrate {audio_bit_rate} kbps below recommended {self.min_audio_bitrate_kbps} kbps"
                )
            
            # Check sample rate
            sample_rate = int(audio_stream.get("sample_rate", 0))
            results["metrics"]["audio_sample_rate"] = f"{sample_rate} Hz"
            
            if sample_rate < 44100:
                results["warnings"].append(f"Low audio sample rate: {sample_rate} Hz")
        
        # Check file size
        file_size_mb = video_path.stat().st_size / (1024 * 1024)
        results["metrics"]["file_size"] = f"{file_size_mb:.2f} MB"
        
        if file_size_mb < 1:
            results["warnings"].append(f"Small file size: {file_size_mb:.2f} MB")
        elif file_size_mb > 100:
            results["warnings"].append(f"Large file size: {file_size_mb:.2f} MB")
        
        # Overall validation result
        results["valid"] = len(results["errors"]) == 0
        
        # Print results
        if results["valid"]:
            print("[VALIDATOR] ✅ Video validation PASSED")
        else:
            print("[VALIDATOR] ❌ Video validation FAILED")
        
        print(f"[VALIDATOR] Metrics:")
        for key, value in results["metrics"].items():
            print(f"[VALIDATOR]   {key}: {value}")
        
        if results["errors"]:
            print(f"[VALIDATOR] Errors:")
            for error in results["errors"]:
                print(f"[VALIDATOR]   ❌ {error}")
        
        if results["warnings"]:
            print(f"[VALIDATOR] Warnings:")
            for warning in results["warnings"]:
                print(f"[VALIDATOR]   ⚠️  {warning}")
        
        return results
    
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
