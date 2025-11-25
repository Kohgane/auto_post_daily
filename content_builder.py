from jinja2 import Template

def build_post(data, template_path="templates/post_template.html"):
    """
    Builds the post content using Jinja2 templates.

    Args:
        data (dict): The data containing article, product, and metadata.
        template_path (str): Path to the Jinja2 template file.

    Returns:
        str: Rendered HTML content.
    """
    with open(template_path, 'r') as file:
        template = Template(file.read())
    return template.render(data)

# Example
if __name__ == "__main__":
    test_data = {
        "title": "Sample Post",
        "content": "This is a sample content for the blog post.",
        "products": [{"name": "Sample Product", "price": "$10.99", "link": "#"}],
    }
    html = build_post(test_data)
    print(html)
