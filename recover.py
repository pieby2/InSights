import json
import os

log_path = r"C:\Users\prakh\.gemini\antigravity\brain\a1cb7998-3a52-420e-b3f5-edc462644bd7\.system_generated\logs\transcript.jsonl"
file_contents = {}

with open(log_path, 'r', encoding='utf-8') as f:
    for line in f:
        try:
            data = json.loads(line)
            if data.get("type") == "MODEL_TOOL_CALL":
                for tc in data.get("tool_calls", []):
                    if tc["name"] == "default_api:write_to_file":
                        args = tc["args"]
                        target = args.get("TargetFile", "")
                        if target.endswith(".py") and "app" in target.replace("\\", "/"):
                            file_contents[target] = args["CodeContent"]
        except Exception as e:
            print(f"Error parsing line: {e}")

# Write them back
for target, content in file_contents.items():
    print(f"Restoring {target}")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, 'w', encoding='utf-8') as f:
        f.write(content)
