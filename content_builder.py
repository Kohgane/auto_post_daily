from jinja2 import Template

class ContentBuilder:
    """
    Builds content dynamically using Jinja2 templates.
    """
    def __init__(self, template_path):
        self.template_path = template_path

    def load_template(self):
        with open(self.template_path, 'r') as file:
            return Template(file.read())

    def build(self, data):
        """
        Build the content based on the provided data and template.
        """
        template = self.load_template()
        return template.render(data)
