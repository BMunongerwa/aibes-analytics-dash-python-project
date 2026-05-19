import ast
from pathlib import Path
p=Path(r"c:\Users\Stm.lab comp\Desktop\AIEBAS DASHBOARD\aibesdashenv\apps\debtors.py")
s=p.read_text()
try:
    ast.parse(s)
    print('AST parse OK')
except Exception as e:
    print('AST error:', e)
