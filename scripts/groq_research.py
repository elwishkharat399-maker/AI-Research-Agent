"""Groq API runner and research synthesis script.

Allows querying Groq's high-speed inference engine directly or using it
to synthesize research reports and follow-up answers for the project.
"""
from pathlib import Path
import argparse
import os
import sys
import json
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv(ROOT / '.env')


def get_groq_config():
    """Retrieve Groq credentials from .env or environment."""
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    if not base_url.endswith("/chat/completions"):
        base_url += "/chat/completions"
    
    # Fast, capable default model on Groq
    model = os.getenv("GROQ_MODEL") or os.getenv("LLM_MODEL") or "llama-3.3-70b-versatile"
    
    # Common fallback aliases if old model ID was configured
    if "gpt-oss" in model or "llama3.2" in model:
        model = "llama-3.3-70b-versatile"

    if not api_key or api_key.startswith("your_"):
        print("\n[ERROR] Groq API key is missing. Set GROQ_API_KEY or LLM_API_KEY in .env.", file=sys.stderr)
        print("Get your free API key at: https://console.groq.com\n", file=sys.stderr)
        sys.exit(1)

    return api_key, base_url, model


def call_groq(prompt: str, system_prompt: str = "You are an expert AI research assistant.", stream: bool = True):
    """Send a completion request to Groq API with streaming or full response."""
    api_key, url, model = get_groq_config()

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2,
        "max_tokens": 2048,
        "stream": stream
    }

    print(f"Connecting to Groq API (Model: {model})...\n")

    try:
        response = requests.post(url, headers=headers, json=payload, stream=stream, timeout=60)
        response.raise_for_status()

        if not stream:
            data = response.json()
            return data["choices"][0]["message"]["content"]

        # Stream the response chunks in real-time
        collected_chunks = []
        for line in response.iter_lines():
            if not line:
                continue
            line_str = line.decode('utf-8')
            if line_str.startswith("data: "):
                data_content = line_str[6:].strip()
                if data_content == "[DONE]":
                    break
                try:
                    chunk_json = json.loads(data_content)
                    delta = chunk_json["choices"][0].get("delta", {})
                    content = delta.get("content", "")
                    if content:
                        print(content, end="", flush=True)
                        collected_chunks.append(content)
                except json.JSONDecodeError:
                    continue

        print("\n")
        return "".join(collected_chunks)

    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "Unknown"
        error_msg = exc.response.text if exc.response is not None else str(exc)
        print(f"\n[HTTP {status} Error from Groq]: {error_msg}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as exc:
        print(f"\n[Connection Error]: {exc}", file=sys.stderr)
        sys.exit(1)


def interactive_chat():
    """Start an interactive command-line chat session with Groq."""
    api_key, _, model = get_groq_config()
    print(f"==================================================")
    print(f"  Groq Interactive Shell (Model: {model})")
    print(f"  Type 'exit' or 'quit' to end the session.")
    print(f"==================================================\n")

    conversation = [
        {"role": "system", "content": "You are a concise, helpful AI research agent."}
    ]

    while True:
        try:
            user_input = input("User > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "q"):
                print("Exiting Groq session.")
                break

            conversation.append({"role": "user", "content": user_input})

            api_key, url, model = get_groq_config()
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": model,
                "messages": conversation,
                "temperature": 0.2,
                "max_tokens": 2048,
                "stream": True
            }

            print("Groq > ", end="", flush=True)
            response = requests.post(url, headers=headers, json=payload, stream=True, timeout=60)
            response.raise_for_status()

            bot_reply = []
            for line in response.iter_lines():
                if not line:
                    continue
                line_str = line.decode('utf-8')
                if line_str.startswith("data: "):
                    data_content = line_str[6:].strip()
                    if data_content == "[DONE]":
                        break
                    try:
                        chunk_json = json.loads(data_content)
                        delta = chunk_json["choices"][0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            print(content, end="", flush=True)
                            bot_reply.append(content)
                    except json.JSONDecodeError:
                        continue
            print("\n")
            conversation.append({"role": "assistant", "content": "".join(bot_reply)})

        except KeyboardInterrupt:
            print("\nSession interrupted.")
            break


def main():
    parser = argparse.ArgumentParser(description="Groq API Script for AI Research Agent")
    parser.add_argument("--prompt", "-p", type=str, help="Prompt or research question to ask Groq")
    parser.add_argument("--interactive", "-i", action="store_true", help="Launch interactive chat mode")
    parser.add_argument("--model", "-m", type=str, default=None, help="Override Groq model (e.g. llama-3.3-70b-versatile, llama-3.1-8b-instant)")
    args = parser.parse_args()

    if args.model:
        os.environ["GROQ_MODEL"] = args.model

    if args.interactive:
        interactive_chat()
    elif args.prompt:
        call_groq(args.prompt)
    else:
        # Default test prompt if nothing passed
        print("No prompt specified. Testing Groq API with a sample research query...\n")
        call_groq("Summarize the significance of Retrieval-Augmented Generation (RAG) in AI research in 3 concise bullet points.")


if __name__ == "__main__":
    main()
