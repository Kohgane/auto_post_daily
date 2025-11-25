from jinja2 import Template

class PostComposer:
    """
    Generate the final post using templates.
    """
    def __init__(self, template_file):
        with open(template_file, "r") as file:
            self.template = Template(file.read())

    def compose(self, article, products, adsense_data):
        return self.template.render(
            title=article["title"],
            content=article["content"],
            image=article["image"],
            source=article["source"],
            products=products,
            adsense=adsense_data,
        )
