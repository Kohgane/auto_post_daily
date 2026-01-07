from jinja2 import Template

class PostBuilder:
    """
    Class to build posts using Jinja2 templates.
    """
    def __init__(self, template_path):
        self.template_path = template_path

    def load_template(self):
        """
        Load Jinja2 template from file.
        """
        with open(self.template_path, "r") as file:
            return Template(file.read())

    def build(self, data):
        """
        Render the post content with fallback values.
        """
        if not data.get("content"):
            data["content"] = "본문 내용을 가져오지 못했습니다. 다른 링크를 참고해주세요."
        if not data.get("image"):
            data["image"] = "https://placekitten.com/200/300"  # Updated fallback placeholder image
        if not data.get("products"):
            data["products"] = []

        # Rendering template
        template = self.load_template()
        return template.render(data)
