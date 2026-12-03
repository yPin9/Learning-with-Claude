import re,html,sys
s=open(sys.argv[1],encoding='utf-8').read()
print('title:', re.search(r'<title>([^<]*)',s).group(1).strip())
want=['1.3.1','1.4.3','1.4.10','1.4.11','2.1.1','2.1.2','2.4.3','2.4.7','2.4.11','2.4.12','2.5.8','3.1.1','3.3.1','3.3.2','3.3.3','4.1.1','4.1.2','4.1.3']
for m in re.finditer(r'<h4[^>]*>(.*?)</h4>',s,re.S):
    head=html.unescape(' '.join(re.sub('<[^>]+>','',m.group(1)).split()))
    n=re.search(r'(\d+\.\d+\.\d+)',head)
    if not n or n.group(1) not in want: continue
    tail=s[m.end():m.end()+3000]
    lv=re.search(r'class="conformance-level">([^<]*)<',tail)
    new=' New' if re.search(r'>\s*New\s*<',tail[:1500]) else ''
    print(f"{head} | {lv.group(1) if lv else '?'}{new}")
