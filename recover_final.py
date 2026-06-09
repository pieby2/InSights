import json
import os

log_path = r"C:\Users\prakh\.gemini\antigravity\brain\a1cb7998-3a52-420e-b3f5-edc462644bd7\.system_generated\logs\transcript.jsonl"
file_contents = {}

with open(log_path, 'r', encoding='utf-8') as f:
    for line in f:
        if 'tool_calls' in line:
            try:
                step = json.loads(line)
                for tc in step.get('tool_calls', []):
                    if tc['name'] == 'write_to_file':
                        args = tc.get('args', {})
                        k_raw = args.get('TargetFile', '')
                        v_raw = args.get('CodeContent', '')
                        
                        try:
                            # They are double-json encoded strings
                            k = json.loads(k_raw) if k_raw.startswith('"') else k_raw
                            v = json.loads(v_raw) if v_raw.startswith('"') else v_raw
                            file_contents[k] = v
                        except Exception as e:
                            print("Error decoding:", k_raw, e)
            except Exception:
                pass

print(f"Found {len(file_contents)} files.")

for k, v in file_contents.items():
    if k.endswith('.py'):
        # Fix paths if they point to C:
        if "resume projects" in k:
            idx = k.find("resume projects")
            # Force the correct base directory
            target = os.path.join(r"c:\Users\prakh\Documents\resume projects\anl", k[idx+16:])
            # Actually, `k` should already be the absolute path. Let's just use it directly, but ensure it's normalized.
            target = os.path.normpath(k)
            print("Restoring:", target)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, 'w', encoding='utf-8') as out:
                out.write(v)
