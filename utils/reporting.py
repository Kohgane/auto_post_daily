# -*- coding: utf-8 -*-
"""
Reporting Module - Generate HTML and JSON reports for Actions runs
Tracks metrics for WordPress and Blogger posts
"""
import os
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


class PostReport:
    """Container for post generation report data"""
    
    def __init__(self, category: str, platform: str):
        self.category = category
        self.platform = platform  # "wordpress" or "blogger"
        self.timestamp = datetime.utcnow().isoformat() + "Z"
        self.success = False
        self.error_message = None
        
        # Core metrics
        self.title = None
        self.url = None
        self.sections_count = 0
        self.sections_total_len = 0
        self.cards_count = 0
        self.hero_url = None
        self.links = []
        self.images = []
        self.alerts = []
        
        # Content validation
        self.content_length = 0
        self.min_length_met = False
        self.has_ko_summary = False
        self.has_conclusion = False
        
        # Additional metadata
        self.crawled_sources_count = 0
        self.generation_time_seconds = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary"""
        return {
            "platform": self.platform,
            "category": self.category,
            "timestamp": self.timestamp,
            "success": self.success,
            "error_message": self.error_message,
            "metrics": {
                "title": self.title,
                "url": self.url,
                "sections_count": self.sections_count,
                "sections_total_len": self.sections_total_len,
                "cards_count": self.cards_count,
                "hero_url": self.hero_url,
                "links_count": len(self.links),
                "images_count": len(self.images),
                "alerts_count": len(self.alerts)
            },
            "validation": {
                "content_length": self.content_length,
                "min_length_met": self.min_length_met,
                "has_ko_summary": self.has_ko_summary,
                "has_conclusion": self.has_conclusion
            },
            "details": {
                "links": self.links,
                "images": self.images,
                "alerts": self.alerts,
                "crawled_sources_count": self.crawled_sources_count,
                "generation_time_seconds": self.generation_time_seconds
            }
        }
    
    def get_summary_text(self) -> str:
        """Get summary text for notifications"""
        lines = []
        lines.append(f"[{self.platform.upper()}] {self.category}")
        lines.append(f"[TITLE] {self.title or 'N/A'}")
        lines.append(f"[SECTIONS] {self.sections_count} sections, {self.sections_total_len} chars")
        lines.append(f"[CARDS] {self.cards_count} product cards")
        lines.append(f"[HERO] {self.hero_url or 'N/A'}")
        lines.append(f"[LINKS] {len(self.links)} external links")
        
        if self.alerts:
            lines.append(f"[ALERT] {', '.join(self.alerts)}")
        
        if self.error_message:
            lines.append(f"[ERROR] {self.error_message}")
        
        if self.url:
            lines.append(f"[URL] {self.url}")
        
        return "\n".join(lines)


class ReportGenerator:
    """Generate HTML and JSON reports"""
    
    def __init__(self, output_dir: str = "out"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.reports: List[PostReport] = []
    
    def add_report(self, report: PostReport):
        """Add a report to the collection"""
        self.reports.append(report)
    
    def save_json(self, filename: Optional[str] = None) -> str:
        """
        Save reports as JSON
        
        Returns:
            Path to saved JSON file
        """
        if filename is None:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"report_{timestamp}.json"
        
        filepath = self.output_dir / filename
        
        data = {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "total_reports": len(self.reports),
            "success_count": sum(1 for r in self.reports if r.success),
            "failure_count": sum(1 for r in self.reports if not r.success),
            "reports": [r.to_dict() for r in self.reports]
        }
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"[Report] JSON saved to {filepath}")
        return str(filepath)
    
    def save_html(self, filename: Optional[str] = None) -> str:
        """
        Save reports as HTML
        
        Returns:
            Path to saved HTML file
        """
        if filename is None:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"report_{timestamp}.html"
        
        filepath = self.output_dir / filename
        
        html = self._generate_html()
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)
        
        print(f"[Report] HTML saved to {filepath}")
        return str(filepath)
    
    def _generate_html(self) -> str:
        """Generate HTML report content"""
        success_count = sum(1 for r in self.reports if r.success)
        failure_count = len(self.reports) - success_count
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Post Generation Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            line-height: 1.6;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        h1 {{
            color: #333;
            border-bottom: 3px solid #007bff;
            padding-bottom: 10px;
        }}
        .summary {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .summary-stats {{
            display: flex;
            gap: 20px;
            margin-top: 15px;
        }}
        .stat {{
            flex: 1;
            padding: 15px;
            border-radius: 5px;
            text-align: center;
        }}
        .stat.success {{
            background: #d4edda;
            color: #155724;
        }}
        .stat.failure {{
            background: #f8d7da;
            color: #721c24;
        }}
        .stat.total {{
            background: #d1ecf1;
            color: #0c5460;
        }}
        .stat-number {{
            font-size: 2em;
            font-weight: bold;
        }}
        .stat-label {{
            font-size: 0.9em;
            margin-top: 5px;
        }}
        .report-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            border-left: 5px solid #007bff;
        }}
        .report-card.success {{
            border-left-color: #28a745;
        }}
        .report-card.failure {{
            border-left-color: #dc3545;
        }}
        .report-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        .report-title {{
            font-size: 1.3em;
            font-weight: bold;
            color: #333;
        }}
        .report-badge {{
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 0.9em;
            font-weight: bold;
        }}
        .badge-success {{
            background: #28a745;
            color: white;
        }}
        .badge-failure {{
            background: #dc3545;
            color: white;
        }}
        .metrics {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 15px;
        }}
        .metric {{
            background: #f8f9fa;
            padding: 10px;
            border-radius: 5px;
        }}
        .metric-label {{
            font-size: 0.85em;
            color: #666;
            margin-bottom: 5px;
        }}
        .metric-value {{
            font-size: 1.1em;
            font-weight: bold;
            color: #333;
        }}
        .details {{
            margin-top: 15px;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 5px;
        }}
        .details-title {{
            font-weight: bold;
            margin-bottom: 10px;
            color: #555;
        }}
        .link-list {{
            list-style: none;
            padding: 0;
        }}
        .link-list li {{
            padding: 5px 0;
            border-bottom: 1px solid #e0e0e0;
        }}
        .link-list a {{
            color: #007bff;
            text-decoration: none;
        }}
        .link-list a:hover {{
            text-decoration: underline;
        }}
        .alert {{
            background: #fff3cd;
            border: 1px solid #ffc107;
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
        }}
        .error {{
            background: #f8d7da;
            border: 1px solid #dc3545;
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
            color: #721c24;
        }}
        .timestamp {{
            color: #666;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <h1>📊 Post Generation Report</h1>
    
    <div class="summary">
        <div class="timestamp">Generated at: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}</div>
        <div class="summary-stats">
            <div class="stat total">
                <div class="stat-number">{len(self.reports)}</div>
                <div class="stat-label">Total Posts</div>
            </div>
            <div class="stat success">
                <div class="stat-number">{success_count}</div>
                <div class="stat-label">Successful</div>
            </div>
            <div class="stat failure">
                <div class="stat-number">{failure_count}</div>
                <div class="stat-label">Failed</div>
            </div>
        </div>
    </div>
"""
        
        # Add individual report cards
        for report in self.reports:
            status_class = "success" if report.success else "failure"
            badge_class = "badge-success" if report.success else "badge-failure"
            badge_text = "SUCCESS" if report.success else "FAILED"
            
            html += f"""
    <div class="report-card {status_class}">
        <div class="report-header">
            <div class="report-title">{report.platform.upper()} - {report.category}</div>
            <span class="report-badge {badge_class}">{badge_text}</span>
        </div>
        
        <div class="metrics">
            <div class="metric">
                <div class="metric-label">Title</div>
                <div class="metric-value">{report.title or 'N/A'}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Sections</div>
                <div class="metric-value">{report.sections_count} ({report.sections_total_len} chars)</div>
            </div>
            <div class="metric">
                <div class="metric-label">Product Cards</div>
                <div class="metric-value">{report.cards_count}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Images</div>
                <div class="metric-value">{len(report.images)}</div>
            </div>
            <div class="metric">
                <div class="metric-label">External Links</div>
                <div class="metric-value">{len(report.links)}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Content Length</div>
                <div class="metric-value">{report.content_length} chars</div>
            </div>
        </div>
"""
            
            if report.url:
                html += f"""
        <div class="details">
            <div class="details-title">Published URL</div>
            <a href="{report.url}" target="_blank">{report.url}</a>
        </div>
"""
            
            if report.alerts:
                html += """
        <div class="alert">
            <strong>⚠️ Alerts:</strong><br>
"""
                for alert in report.alerts:
                    html += f"            • {alert}<br>\n"
                html += "        </div>\n"
            
            if report.error_message:
                html += f"""
        <div class="error">
            <strong>❌ Error:</strong><br>
            {report.error_message}
        </div>
"""
            
            html += "    </div>\n"
        
        html += """
</body>
</html>
"""
        return html


# Convenience function
def create_report(category: str, platform: str) -> PostReport:
    """Create a new post report"""
    return PostReport(category, platform)
