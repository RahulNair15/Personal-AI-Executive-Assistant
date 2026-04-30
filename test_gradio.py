import gradio as gr
import traceback

def chat_func(text, history):
    try:
        print("History received:", history)
        return history + [{"role": "user", "content": text}, {"role": "assistant", "content": "hello"}]
    except Exception as e:
        print("Error in chat_func:", e)
        traceback.print_exc()
        raise

with gr.Blocks() as demo:
    bot = gr.Chatbot()
    txt = gr.Textbox()
    txt.submit(chat_func, [txt, bot], [bot])

if __name__ == "__main__":
    # Submit locally directly to function
    try:
        res = chat_func("hello", [])
        print("Test 1:", res)
    except Exception as e:
        print("Test 1 failed", e)
