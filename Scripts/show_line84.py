from pathlib import Path
p=Path(r"c:\Users\Stm.lab comp\Desktop\AIEBAS DASHBOARD\aibesdashenv\apps\debtors.py")
s=p.read_text().splitlines()
ln=84
if ln<=len(s):
    line=s[ln-1]
    print('LINE',ln,':',repr(line))
    for i,ch in enumerate(line, start=1):
        print(i,hex(ord(ch)),ch)
else:
    print('file has',len(s),'lines')
