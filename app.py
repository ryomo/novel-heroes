import gradio as gr
import modal
from rich.themes import DEFAULT

MODAL_APP_NAME = "llm-server"

DEFAULT_SYSTEM_PROMPT = (
    "You are a friendly Chatbot. Please respond in the same language as the user."
)


def respond(
    message,
    history: list,
    system_prompt,
):
    # Convert Gradio history to Gemma3 history
    def gradio_to_gemma3(hist, system_prompt):
        gemma3_hist = []
        if not hist:
            # Add system prompt at the beginning
            gemma3_hist.append(
                {"role": "system", "content": [{"type": "text", "text": system_prompt}]}
            )
        for h in hist:
            # Gradio: {'role': ..., 'content': ..., ...}
            # Gemma3: {'role': ..., 'content': [{'type': 'text', 'text': ...}]}
            if isinstance(h.get("content"), list):
                # If already in Gemma3 format, keep as is
                gemma3_hist.append({"role": h.get("role"), "content": h.get("content")})
            else:
                gemma3_hist.append(
                    {
                        "role": h.get("role"),
                        "content": [{"type": "text", "text": h.get("content", "")}],
                    }
                )
        # Add current user input
        gemma3_hist.append(
            {"role": "user", "content": [{"type": "text", "text": message}]}
        )
        return gemma3_hist

    gemma_formatted_history = gradio_to_gemma3(history, system_prompt)

    model = modal.Cls.from_name(MODAL_APP_NAME, "VLLMModel")()

    response = ""
    for chunk in model.generate_stream.remote_gen(gemma_formatted_history):
        response += chunk
        yield response

    # Add to Gradio history
    history.append({"role": "assistant", "content": response})


def letter_counter(word, letter) -> int:
    """Count the occurrences of a letter in a word."""
    return word.lower().count(letter.lower())


def reverse_text(text) -> str:
    """Reverse the input text."""
    return text[::-1]


if gr.NO_RELOAD:
    """
    Skip the auto-reloading here.
    https://www.gradio.app/guides/developing-faster-with-reload-mode#controlling-the-reload
    """
    pass


with gr.Blocks() as demo:

    with gr.Tab("Chat"):
        gr.Markdown(
            "⚠️ **Note:** Cold start may take up to 4 minutes. Please wait patiently for the initial response."
        )
        gr.ChatInterface(
            fn=respond,
            type="messages",
            additional_inputs=[
                gr.Textbox(value=DEFAULT_SYSTEM_PROMPT, label="System Prompt"),
            ],
        )

    with gr.Tab("Letter Counter"):
        word = gr.Textbox(label="Word")
        letter = gr.Textbox(label="Letter")
        count = gr.Number(label="Count")
        btn = gr.Button("Count")
        btn.click(letter_counter, [word, letter], count)

    with gr.Tab("Reverse Text"):
        input_text = gr.Textbox(label="Text")
        output_text = gr.Textbox(label="Reversed")
        btn2 = gr.Button("Reverse")
        btn2.click(reverse_text, input_text, output_text)

if __name__ == "__main__":
    # Launch the Gradio app with MCP server enabled
    demo.launch(mcp_server=True)
