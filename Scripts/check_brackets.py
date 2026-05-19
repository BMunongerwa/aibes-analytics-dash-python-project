from pathlib import Path
p=Path(r"c:\Users\Stm.lab comp\Desktop\AIEBAS DASHBOARD\aibesdashenv\apps\debtors.py")
s=p.read_text()
stack=[]
pairs={'(':')','[':']','{':'}'}
line=1
col=0
for ch in s:
    if ch=='\n':
        line+=1
        col=0
        continue
    col+=1
    if ch in '([{':
        stack.append((ch,line,col))
    elif ch in ')]}':
        if not stack:
            print('Unmatched closing',ch,'at',line,col)
            break
        top,tl,tc=stack.pop()
        if pairs.get(top)!=ch:
            print('Mismatched',top,'at',tl,tc,'vs',ch,'at',line,col)
            break
else:
    if stack:
        print('Unclosed at EOF, top:',stack[-1])
    else:
        print('All matched')
print('--- Stack trace (remaining items) ---')
for itm in stack:
    print(itm)
