"""SYNTHETIC fixture: the one shared Mistral client. Uses the global host."""

import os

from mistralai.client import Mistral

client = Mistral(api_key=os.environ["MISTRAL_API_KEY"], server_url="https://api.mistral.ai")
