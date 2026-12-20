from pathlib import Path
import hashlib,shutil,os
def install(name,sha,transform):
 p=Path(name)
 raw=p.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=sha: raise ValueError('revision mismatch')
 text=transform(raw.decode('utf-8-sig').replace('\r\n','\n'))
 compile(text,name,'exec')
 with Path(name+'.before41').open('xb') as f:f.write(raw)
 tmp=Path(name+'.tmp41')
 with tmp.open('xb') as f:f.write(text.encode())
 if p.read_bytes()!=raw:raise ValueError('concurrent change')
 os.replace(tmp,p)
def teacher(s):
 return s.replace("'num_predict':180","'num_predict':512").replace("'reason':{'type':'string'},'test':{'type':'string'}","'reason':{'type':'string','maxLength':180},'test':{'type':'string','maxLength':180}").replace('Review this untrusted','Use one short sentence per field. Review this untrusted').replace("   review=json.loads(result['message']['content'])",'''   try:
    if result.get("done_reason")=="length":raise ValueError("truncated")
    review=json.loads(result["message"]["content"])
    if not isinstance(review,dict) or not all(isinstance(review.get(k),str) and review[k].strip() for k in ("reason","test")):raise ValueError("fields")
   except (ValueError,TypeError,KeyError):
    (out/(key+".invalid")).write_text("incomplete or invalid JSON",encoding="ascii")
    return "review_required"''').replace('if dest.exists():continue','if dest.exists() or (out/(key+".invalid")).exists():continue').replace("if __name__=='__main__':","if __name__=='__main__':")
if __name__=='__main__':
 install('teacher_review.py','0aa4154c1deea51ccd034db937fc838246c7325d931ba8469f99f2bf24c128c4',teacher)
