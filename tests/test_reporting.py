# -*- coding: utf-8 -*-
"""
Tests for reporting module
"""
import os
import sys
import json
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from utils.reporting import PostReport, ReportGenerator, create_report


def test_post_report_creation():
    """Test creating a post report"""
    report = PostReport("tech", "wordpress")
    
    assert report.category == "tech"
    assert report.platform == "wordpress"
    assert report.success == False
    assert report.timestamp is not None


def test_post_report_to_dict():
    """Test converting report to dictionary"""
    report = create_report("fashion", "blogger")
    report.title = "Test Title"
    report.url = "https://example.com/post"
    report.success = True
    report.sections_count = 5
    report.sections_total_len = 2500
    report.cards_count = 6
    
    data = report.to_dict()
    
    assert data["category"] == "fashion"
    assert data["platform"] == "blogger"
    assert data["success"] == True
    assert data["metrics"]["title"] == "Test Title"
    assert data["metrics"]["sections_count"] == 5


def test_post_report_summary_text():
    """Test getting summary text"""
    report = create_report("travel", "wordpress")
    report.title = "Paris Travel Guide"
    report.sections_count = 4
    report.sections_total_len = 1800
    report.cards_count = 6
    report.hero_url = "https://example.com/hero.jpg"
    report.links = ["link1", "link2"]
    report.alerts = ["Low image count"]
    
    summary = report.get_summary_text()
    
    assert "[WORDPRESS]" in summary
    assert "[TITLE]" in summary
    assert "Paris Travel Guide" in summary
    assert "[SECTIONS]" in summary
    assert "[CARDS]" in summary
    assert "[HERO]" in summary
    assert "[LINKS]" in summary
    assert "[ALERT]" in summary


def test_report_generator_initialization():
    """Test report generator initialization"""
    output_dir = "/tmp/test_reports"
    gen = ReportGenerator(output_dir=output_dir)
    
    assert gen.output_dir == Path(output_dir)
    assert len(gen.reports) == 0


def test_report_generator_add_report():
    """Test adding reports to generator"""
    gen = ReportGenerator(output_dir="/tmp/test_reports")
    
    report1 = create_report("tech", "wordpress")
    report1.success = True
    
    report2 = create_report("fashion", "blogger")
    report2.success = False
    
    gen.add_report(report1)
    gen.add_report(report2)
    
    assert len(gen.reports) == 2


def test_report_generator_save_json(tmp_path):
    """Test saving JSON report"""
    gen = ReportGenerator(output_dir=str(tmp_path))
    
    report = create_report("music", "wordpress")
    report.title = "Album Reviews"
    report.success = True
    gen.add_report(report)
    
    json_path = gen.save_json("test_report.json")
    
    assert os.path.exists(json_path)
    
    # Verify JSON content
    with open(json_path, "r") as f:
        data = json.load(f)
    
    assert "generated_at" in data
    assert data["total_reports"] == 1
    assert data["success_count"] == 1
    assert data["failure_count"] == 0
    assert len(data["reports"]) == 1


def test_report_generator_save_html(tmp_path):
    """Test saving HTML report"""
    gen = ReportGenerator(output_dir=str(tmp_path))
    
    report1 = create_report("tech", "wordpress")
    report1.title = "Tech News"
    report1.success = True
    report1.url = "https://example.com/tech"
    
    report2 = create_report("travel", "blogger")
    report2.title = "Travel Guide"
    report2.success = False
    report2.error_message = "API connection failed"
    
    gen.add_report(report1)
    gen.add_report(report2)
    
    html_path = gen.save_html("test_report.html")
    
    assert os.path.exists(html_path)
    
    # Verify HTML content
    with open(html_path, "r") as f:
        html = f.read()
    
    assert "<!DOCTYPE html>" in html
    assert "Post Generation Report" in html
    assert "Tech News" in html
    assert "Travel Guide" in html
    assert "SUCCESS" in html
    assert "FAILED" in html


def test_create_report_convenience():
    """Test convenience function"""
    report = create_report("blockchain", "wordpress")
    
    assert isinstance(report, PostReport)
    assert report.category == "blockchain"
    assert report.platform == "wordpress"


if __name__ == "__main__":
    import tempfile
    
    # Run basic tests
    test_post_report_creation()
    test_post_report_to_dict()
    test_post_report_summary_text()
    test_report_generator_initialization()
    test_report_generator_add_report()
    
    # Tests with temp directory
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        test_report_generator_save_json(tmp_path)
        test_report_generator_save_html(tmp_path)
    
    test_create_report_convenience()
    
    print("✓ All reporting tests passed")
