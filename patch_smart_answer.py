with open('app.py', 'r', encoding='utf-8') as f:
    src = f.read()

# Find smart_answer start
start = src.find('def smart_answer(')
# Find next top-level def after _single_answer (which is def refresh_cache or def build_context)
# We need to skip past both def smart_answer AND def _single_answer
tmp = src.find('\ndef ', start + 10)           # end of smart_answer = start of _single_answer
end = src.find('\ndef ', tmp + 10)             # end of _single_answer = start of next func

with open('new_smart_answer.py', 'r', encoding='utf-8') as f:
    new_fn = f.read()

result = src[:start] + new_fn + src[end:]
with open('app.py', 'w', encoding='utf-8') as f:
    f.write(result)
print(f"Patched. Size: {len(result)} | Replaced chars {start}-{end}")
