def generate_summary_title(article_titles):
    """
    Generate a summary title from a list of article titles.
    """
    # Example logic: Use the most relevant title from the articles
    if article_titles:
        return f"{article_titles[0]} 등 {len(article_titles)}개의 제목 종합"  # Example dynamic logic
    return "Dynamic Blog Title"
