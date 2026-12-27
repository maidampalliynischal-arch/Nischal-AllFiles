import os
from dotenv import load_dotenv
from scraper2 import fetch_website_contents
from IPython.display import Markdown, display
from openai import OpenAI

load_dotenv(override=True)
api_key = os.getenv('OPENAI_API_KEY')


if not api_key:
    print("No API key was found - please head over to the troubleshooting notebook in this folder to identify & fix!")
elif not api_key.startswith("sk-proj-"):
    print("An API key was found, but it doesn't start sk-proj-; please check you're using the right key - see troubleshooting notebook")
elif api_key.strip() != api_key:
    print("An API key was found, but it looks like it might have space or tab characters at the start or end - please remove them - see troubleshooting notebook")
else:
    print("API key found and looks good so far!")   

message = "Hello, GPT! This is my first message to you! Hi!"
messages = [{"role": "user", "content": message}]
messages

openai = OpenAI()
response = openai.chat.completions.create(model= "gpt-6-luna", reasoning_effort = "none", messages=messages)
print(response.choices[0].message.content)