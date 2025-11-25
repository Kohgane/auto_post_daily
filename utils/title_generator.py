def generate_summary_title(article_titles, language="en-ko"):
    """
    Generate a summary title mixing English and Korean.
    """
    # Example: Use the most relevant title from the articles
    if language == "en-ko" and article_titles:
        primary_title = article_titles[0]
        return f"{primary_title} - 우리가 주목한 트렌드"  # Example dynamic logic
    return "Dynamic Blog Title"
