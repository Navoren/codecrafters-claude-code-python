import argparse
import os
import sys
import json
import subprocess

from openai import OpenAI

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")

is_local = os.getenv("local", "false").lower() == "true"

if is_local:
    MODEL = "z-ai/glm-4.5-air:free"
else:
    MODEL = "anthropic/claude-haiku-4.5"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    toolsConifg = [
        {
            "type": "function",
            "function": {
                "name": "Read",
                "description": "Read and return the contents of a file",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "The path to the file to read"
                            }
                        },
                        "required": ["file_path"]
                    }
                }
        },
        {
            "type": "function",
            "function": {
                    "name": "Write",
                    "description": "Write content to a file",
                    "parameters": {
                    "type": "object",
                    "required": ["file_path", "content"],
                    "properties": {
                        "file_path": {
                        "type": "string",
                        "description": "The path of the file to write to"
                        },
                        "content": {
                        "type": "string",
                        "description": "The content to write to the file"
                        }
                    }
                    }
                }
        },
        {
            "type": "function",
            "function": {
                "name": "Bash",
                "description": "Execute a shell command",
                "parameters": {
                "type": "object",
                "required": ["command"],
                "properties": {
                    "command": {
                    "type": "string",
                    "description": "The command to execute"
                    }
                }
                }
            }
        }
    ]

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    messages = [{"role": "user", "content": args.p}]

    while True:
        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=toolsConifg,
        )

        if not chat.choices:
            raise RuntimeError("no choices in response")

        message = chat.choices[0].message
        messages.append(message)

        if message.tool_calls:
            for tool_call in message.tool_calls:
                fn = tool_call.function
                function_name = fn.name
                function_args = json.loads(fn.arguments)

                if function_name == "Read":
                    file_path = function_args["file_path"]
                    with open(file_path, "r") as f:
                        content = f.read()

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": content,
                    })

                elif function_name == "Write":
                    file_path = function_args["file_path"]
                    content = function_args["content"]

                    with open(file_path, "w") as f:
                        f.write(content)

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "File written successfully"
                    })

                elif function_name == "Bash":
                    command = function_args["command"]

                    try:
                        result = subprocess.run(
                            command,
                            shell=True,
                            capture_output=True,
                            text=True,
                            cwd=os.getcwd(),
                        )

                        output = result.stdout + result.stderr

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": output.strip() if output.strip() else "Command executed successfully"
                        })

                    except Exception as e:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": f"Error executing command: {str(e)}"
                        })
            

            continue

        print(message.content)
        break
    

    print("Logs from your program will appear here!", file=sys.stderr)


if __name__ == "__main__":
    main()
