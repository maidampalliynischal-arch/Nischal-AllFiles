import ollama
import gradio as gr
import torch
from diffusers import AutoPipelineForText2Image


pipe = AutoPipelineForText2Image.from_pretrained("stabilityai/sd-turbo", torch_dtype=torch.float16, variant="fp16").to("cuda")

def artist(prompt):
    if not prompt or not prompt.strip():
        raise gr.Error("Please provide a valid prompt.")
    try:
        image = pipe(
            prompt, 
            num_inference_steps=2,
            guidance_scale=0.0,
            height=512,
            width=512,
        ).images[0]
        return image
    except Exception as e:
        raise gr.Error(f"Error generating image: {e}")

def to_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            p.get("text", "") if isinstance(p, dict) else str(p)
            for p in content
        )
    return str(content)

def chat(text, history):
    try:
        messages = [{"role" : h["role"], "content" : to_text(h["content"])} for h in history]
        messages.append({"role" : "user", "content" : to_text(text)})
        reply = ""
        for response in ollama.chat(
            model = "llama3.2",
            messages = messages,
            stream = True,
        ):
            reply += response["message"]["content"]
            yield reply
    except Exception as e:
        yield f"Error {e}"

next_target = gr.ChatInterface(fn = chat, title = "Ask Llama")
art_tab = gr.Interface(fn = artist, inputs = gr.Textbox(label="Describe the picture"), outputs = gr.Image(label="Result"), title="Text to Image Generation")
gr.TabbedInterface([next_target, art_tab], ["Chat", "Art"]).launch()