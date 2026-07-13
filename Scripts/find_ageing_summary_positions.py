from pathlib import Path
p = Path(r'c:\Users\Stm.lab comp\OneDrive\Desktop\AIEBAS DASHBOARD\aibesdashenv\apps\debtors.py')
text = p.read_text(encoding='utf-8')
idx = 0
while True:
    i = text.find('# Ageing Summary callback', idx)
    if i == -1:
        break
    print('found at', i)
    print(repr(text[max(0, i-40):i+60]))
    idx = i + 1
