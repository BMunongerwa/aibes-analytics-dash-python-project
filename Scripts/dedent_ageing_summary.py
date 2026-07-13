import re
from pathlib import Path
p = Path(__file__).resolve().parents[1] / 'apps' / 'debtors.py'
s = p.read_text(encoding='utf-8')
start_m = re.search(r'^[ \t]*# Ageing Summary callback', s, flags=re.M)
end_m = re.search(r'^[ \t]*# --- Insights modals callbacks ---', s, flags=re.M)
if not start_m or not end_m:
    print('Markers not found; no changes made')
else:
    start = start_m.start()
    end = end_m.start()
    block = s[start:end]
    # Dedent up to 4 spaces from each line in the block
    lines = block.splitlines()
    new_lines = [(ln[4:] if ln.startswith('    ') else ln) for ln in lines]
    new_block = '\n'.join(new_lines)
    new_s = s[:start] + new_block + s[end:]
    p.write_text(new_s, encoding='utf-8')
    print('Dedented block and wrote file:', str(p))
