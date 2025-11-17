# content/generators.py
# -*- coding: utf-8 -*-
import os, re, logging, random, base64, json, urllib.parse
from datetime import datetime
from typing import List, Dict, Tuple
from bs4 import BeautifulSoup as BS
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "templates")
env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))
logger = logging.getLogger("generators")
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

# utility functions (same as provided in the last assistant message) ...
# For brevity in the tool call, include the full final content identical to the last provided generators.py content