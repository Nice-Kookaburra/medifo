import json, re, html
from pathlib import Path
from bs4 import BeautifulSoup

SOURCE=Path('/mnt/data/files/Pasted text(20261031-081919).txt')
OUTPUT=Path('/mnt/data/supplement_documents_cleaned.json')
REPORT=Path('/mnt/data/supplement_cleaning_report.txt')

def clean_text(raw):
    raw=html.unescape(raw or '')
    soup=BeautifulSoup(raw,'html.parser')
    for tag in soup(['script','style','noscript']): tag.decompose()
    # Keep headings and table cells distinguishable, even when source HTML is malformed.
    for tag in soup.find_all(['h1','h2','h3','h4','h5','h6']):
        tag.insert_before('\n\n')
        tag.insert_after('\n')
    for tag in soup.find_all(['p','li','tr','br']): tag.insert_before('\n')
    for tag in soup.find_all(['td','th']): tag.insert_after(' | ')
    text=soup.get_text(separator=' ',strip=False)
    text=html.unescape(text)
    text=text.replace('\xa0',' ').replace('\u200b','')
    text=re.sub(r'[ \t]+',' ',text)
    text=re.sub(r' *\| *(?:\| *)+',' | ',text)
    text=re.sub(r' *\n *','\n',text)
    text=re.sub(r'\n{3,}','\n\n',text)
    return text.strip(' \n|')

with SOURCE.open(encoding='utf-8') as f: data=json.load(f)
cleaned=[];empty=[];changed=0; length_before=length_after=0
for item in data:
    new=dict(item)
    old=item.get('text','')
    new['text']=clean_text(old)
    length_before+=len(old);length_after+=len(new['text'])
    changed+=(new['text']!=old)
    if not new['text']: empty.append(item.get('id'))
    cleaned.append(new)
with OUTPUT.open('w',encoding='utf-8') as f: json.dump(cleaned,f,ensure_ascii=False,indent=2)
REPORT.write_text(f'''Supplement dataset cleaning report\n\nSource records: {len(data)}\nOutput records: {len(cleaned)}\nChanged text fields: {changed}\nEmpty text records after cleaning: {len(empty)}\nTotal text characters before: {length_before:,}\nTotal text characters after: {length_after:,}\n\nOperations:\n- Decode HTML entities (including repeated encodings where present).\n- Remove HTML/XML presentation tags while retaining visible text.\n- Remove script, style and noscript blocks.\n- Preserve paragraph, heading, list, row and cell boundaries as readable text.\n- Normalize whitespace.\n- Preserve original id, title, source, url, topic, and all other metadata.\n- Preserve original record count and ordering; no source text was added from outside the dataset.\n\nCautions:\n- This is markup and whitespace cleaning, not semantic re-chunking.\n- Original source segments may contain duplicated or incomplete context; inspect before indexing.\n- The source may include unrelated supplements; no topic filtering was applied.\n- Rebuild the vector and BM25 indexes from this file to see changes.\n''',encoding='utf-8')
print(REPORT.read_text())
print('Example:',cleaned[624]['text'][:700])
