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
        Render content using the template and data.
        """
        template = self.load_template()
        return template.render(data)
