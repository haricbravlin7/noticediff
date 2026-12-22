
import argparse, os, json, re, shutil, subprocess, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DAY = r"Mon|Tue|Wed|Thu|Fri|Sat|Sun"
ROW = re.compile(r"\s*(?P<course>[A-Z]{2,6}\d{2,4})\s+(?P<section>[A-Z][A-Z0-9]?)\s+(?P<day>"+DAY+r")\s+(?P<time>(?:[01]\d|2[0-3]):[0-5]\d)(?:\s+(?P<room>(?:Lab|Room)\s+\d{1,4}))?\s*", re.I)
ORIGINAL = "CS301 A Tue 14:00 Lab 2\nCS305 A Wed 10:30 Room 204\nCS301 B Tue 16:00 Lab 3"
UPDATED = "CS301 B Tue 18:00 Lab 3\nCS305 A Wed 10:30 Room 204\nCS301 A Tue 15:00 Lab 4"
CROP = "CS301 A Tue 15:00\nCS305 A Wed 10:30 Room 204"

def parse(text, section):
    rows, warnings = {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.strip().casefold() == "course section day time room":
            continue
        m = ROW.fullmatch(line)
        if not m:
            warnings.append(f"Line {n} could not be read as a schedule row. Check it against the image.")
            continue
        d = m.groupdict()
        if d["section"].upper() != section:
            continue
        k = d["course"].upper()
        if k in rows:
            rows[k] = None
            warnings.append(f"{k} appears more than once in Section {section}; cannot pair it safely.")
            continue
        rows[k] = dict(day=d["day"].title(), time=d["time"], room=" ".join(d["room"].title().split()) if d["room"] else None)
    return rows, warnings

def compare(before, after, section):
    section = section.strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]?", section):
        raise ValueError("Use a section such as A or B2.")
    a, aw = parse(before, section)
    b, bw = parse(after, section)
    result = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x is None or y is None:
            reason = "Duplicate course rows" if ((k in a and x is None) or (k in b and y is None)) else "Not visible in both versions; no cancellation or addition inferred"
            result.append(dict(course=k,status="Check source",changes=[],reason=reason))
            continue
        changes = []
        missing = []
        for field in ("day","time","room"):
            if not x[field] or not y[field]:
                missing.append(field)
            elif x[field] != y[field]:
                changes.append(f"{field.title()}: {x[field]} → {y[field]}")
        result.append(dict(course=k,status="Check source" if missing else "Changed" if changes else "Unchanged",changes=changes,reason=("Unverified: "+", ".join(missing)) if missing else ""))
    return dict(rows=result,warnings=["Old: "+w for w in aw]+["New: "+w for w in bw],section=section)

HTML = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>NoticeDiff</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101b2d;color:#f2f7ff;font:16px/1.5 system-ui,sans-serif}main{max-width:1010px;margin:auto;padding:40px 22px}header{border-bottom:1px solid #32455e;margin-bottom:24px;padding-bottom:22px}.eyebrow{font-weight:800;color:#99d7ff;font-size:.76rem;letter-spacing:.19em;text-transform:uppercase}h1{font-size:clamp(2.45rem,7vw,4.1rem);line-height:1;margin:.3em 0;color:#f5faff}h2{font-size:1.18rem;margin:0 0 12px}.muted,small{color:#c1cde0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}.card{background:#192943;border:1px solid #385071;border-radius:18px;padding:17px}.panel{margin-top:18px}.bar{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:16px 0}button{cursor:pointer;border:1px solid #6786b0;background:#243f64;color:#f7fbff;border-radius:10px;font:inherit;padding:8px 13px}button.primary{background:#91d4ff;color:#102236;border-color:#91d4ff;font-weight:800}button:disabled{opacity:.55}input,textarea{font:inherit}input[type=text],textarea{background:#102039;color:#f4faff;border:1px solid #6681a6;border-radius:8px;padding:8px}input[type=text]{width:60px}textarea{width:100%;min-height:138px;font-family:ui-monospace,monospace;margin:8px 0;font-size:.9rem}input[type=file]{width:100%;margin-bottom:8px}img{display:block;max-width:100%;max-height:180px;margin-top:8px;border-radius:8px;background:#fff}[hidden]{display:none!important}.pill{font-weight:800;color:#b3e5ff}.warn{color:#ffda9c}.row{margin:10px 0;padding:10px 12px;border-left:3px solid #79bdff;background:#13223a}.row p{margin:4px 0}.row small{display:block}:focus-visible{outline:3px solid #fbbf79;outline-offset:3px}@media(max-width:660px){main{padding:25px 14px}.grid{grid-template-columns:1fr}}
</style>
<main><header><div class=eyebrow>Campus tools · College/University</div><h1>NoticeDiff</h1><p>Two timetable screenshots. Only changes for your section.</p><div class=muted>Local image reading. Review the extracted text before trusting a change; missing rows are never treated as cancellations.</div></header>
<div class=bar><button id=example>Load clear example</button><button id=crop>Load cropped example</button></div>
<div class=grid>
<section class=card><h2>1. Old timetable</h2><label for=oldfile>Image file (optional)</label><input id=oldfile type=file accept="image/png,image/jpeg"><img id=oldimg hidden alt="Old timetable source preview"><label for=oldtext>Extracted or pasted rows</label><textarea id=oldtext spellcheck=false placeholder="CS301 A Tue 14:00 Lab 2"></textarea><small id=oldnote aria-live=polite></small></section>
<section class=card><h2>2. Updated timetable</h2><label for=newfile>Image file (optional)</label><input id=newfile type=file accept="image/png,image/jpeg"><img id=newimg hidden alt="Updated timetable source preview"><label for=newtext>Extracted or pasted rows</label><textarea id=newtext spellcheck=false placeholder="CS301 A Tue 15:00 Lab 4"></textarea><small id=newnote aria-live=polite></small></section>
</div>
<div class=bar><label for=section>Section</label><input id=section type=text value=A maxlength=2><button id=run class=primary>Compare</button></div>
<small>Supported row format: course code, section, weekday (Mon–Sun), 24-hour time, and Lab/Room number. One meeting per course per section.</small>
<section id=results class="card panel" aria-live=polite><h2>3. Review changes</h2><p class=muted>Start with an example or provide two timetables.</p></section></main>
<script>
const by=id=>document.getElementById(id); const sources={old:0,new:0}; let serial=0;
const el=(tag,value,cls)=>{let e=document.createElement(tag);e.textContent=value;if(cls)e.className=cls;return e};
async function send(path,body){let response=await fetch(path,{method:'POST',body});let data=await response.json();if(!response.ok)throw Error(data.error||'Request failed');return data}
for(let side of ['old','new'])by(side+'file').onchange=async(event)=>{
  let file=event.target.files[0]; if(!file)return; let turn=++sources[side], im=by(side+'img');
  if(im.dataset.blob) URL.revokeObjectURL(im.dataset.blob);
  let url=URL.createObjectURL(file);im.src=url;im.dataset.blob=url;im.hidden=false;
  by(side+'text').value='';by(side+'note').textContent='Reading image locally…';
  try{let data=await send('/ocr',file);if(turn!==sources[side])return;by(side+'text').value=data.text;by(side+'note').textContent='OCR draft. Double-check rows against the image.'}
  catch(error){if(turn===sources[side])by(side+'note').textContent=error.message+' You can paste or correct the rows.'}
};
async function sample(cropped){for(let side of ['old','new']){++sources[side];let im=by(side+'img');if(im.dataset.blob) URL.revokeObjectURL(im.dataset.blob);delete im.dataset.blob;im.hidden=true;by(side+'file').value='';by(side+'note').textContent='Fictional example.'}
  const data=await (await fetch(cropped?'/example?crop=1':'/example')).json();by('section').value='A';by('oldtext').value=data.old;by('newtext').value=data.new;await run();
}
async function run(){
  const turn=++serial, results=by('results');results.replaceChildren(el('h2','3. Review changes'));
  const old=by('oldtext').value,newer=by('newtext').value;
  if(!old.trim()||!newer.trim()){results.append(el('p','Enter the text for both versions first.','warn'));return;}
  try{const data=await send('/compare',JSON.stringify({old,new:newer,section:by('section').value}));if(turn!==serial)return;
  results.append(el('p','Section '+data.section+' · '+data.rows.filter(x=>x.status==='Changed').length+' changed · '+data.rows.filter(x=>x.status==='Check source').length+' need a source check','pill'));
  if(data.rows.length===0)results.append(el('p','No readable rows for this section. Verify the input; this does not mean there are no changes.','warn'));
  for(const row of data.rows){const pane=el('div','','row'), status=row.status==='Check source'?'warn':'pill';
    pane.append(el('strong',row.course+' · '+row.status,status));
    for(const c of row.changes)pane.append(el('p',c));
    if(row.reason)pane.append(el('small',row.reason));
    results.append(pane);}
  for(const warning of data.warnings)results.append(el('p',warning,'warn'));
  }catch(error){if(turn===serial)results.append(el('p',error.message,'warn'))}
}
by('example').onclick=()=>sample(false);by('crop').onclick=()=>sample(true);by('run').onclick=run;
</script></html>"""

def ocr(image):
    if not image.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ValueError("Use a PNG or JPEG file.")
    exe = shutil.which("tesseract")
    if not exe:
        raise ValueError("Tesseract is not installed.")
    try:
        p = subprocess.run([exe,"stdin","stdout","-l","eng","--psm","6"],input=image,capture_output=True,timeout=25,env={**os.environ,"OMP_THREAD_LIMIT":"1"})
    except subprocess.TimeoutExpired:
        raise ValueError("Image reading timed out. Try a smaller screenshot.")
    out = p.stdout.decode("utf-8",errors="replace").strip()
    if p.returncode != 0 or not out:
        raise ValueError("No usable text could be read.")
    return out

class Handler(BaseHTTPRequestHandler):
    def output(self, status, data, mime):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)
    def send_json(self, status, value):
        self.output(status,json.dumps(value).encode(),"application/json")
    def do_GET(self):
        if self.path == "/":
            self.output(200,HTML.encode(),"text/html; charset=utf-8")
        elif self.path in ("/example","/example?crop=1"):
            self.send_json(200,{"old":ORIGINAL,"new":CROP if "?" in self.path else UPDATED})
        else:
            self.send_json(404,{"error":"Not found."})
    def do_POST(self):
        if self.headers.get("Origin") not in (None,f"http://localhost:{self.server.server_port}",f"http://127.0.0.1:{self.server.server_port}"):
            self.send_json(403,{"error":"This application only accepts local requests."})
            return
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= (4*1024*1024 if self.path == "/ocr" else 64*1024):
                raise ValueError("Missing input or file is too large.")
            if self.path not in ("/compare","/ocr"):
                self.send_json(404,{"error":"Not found."}); return
            raw=self.rfile.read(size)
            if self.path == "/ocr":
                self.send_json(200,{"text":ocr(raw)})
            else:
                data=json.loads(raw)
                if not isinstance(data,dict) or any(not isinstance(data.get(k),str) for k in ("old","new","section")):
                    raise ValueError("Both schedules and section must be text.")
                self.send_json(200,compare(data["old"],data["new"],data["section"]))
        except (ValueError,UnicodeError) as e:
            self.send_json(400,{"error":str(e)})

class Tests(unittest.TestCase):
    def test_section(self):
        got=compare(ORIGINAL,UPDATED,"a")["rows"]
        self.assertEqual(got[0]["changes"],["Time: 14:00 → 15:00","Room: Lab 2 → Lab 4"])
        self.assertEqual(got[1]["status"],"Unchanged")
        self.assertNotIn("18:00",str(got))
    def test_reorder(self):
        got=compare(ORIGINAL,"\n".join(reversed(ORIGINAL.splitlines())),"A")
        self.assertTrue(all(x["status"]=="Unchanged" for x in got["rows"]))
    def test_cropped(self):
        x=compare(ORIGINAL,CROP,"A")["rows"][0]
        self.assertEqual(x["changes"],["Time: 14:00 → 15:00"])
        self.assertEqual(x["status"],"Check source")
        self.assertEqual(x["reason"],"Unverified: room")
    def test_missing(self):
        x=compare(ORIGINAL,"","A")["rows"][0]
        self.assertEqual(x["status"],"Check source")
        self.assertIn("no cancellation",x["reason"])
    def test_duplicates(self):
        x=compare(ORIGINAL,UPDATED+"\nCS301 A Fri 11:00 Lab 1","A")
        self.assertEqual(x["rows"][0]["changes"],[])
        self.assertIn("more than once",x["warnings"][0])
    def test_bad_clock(self):
        x=compare("CS301 A Tue 29:99 Lab 2",UPDATED,"A")
        self.assertEqual(x["rows"][0]["status"],"Check source")
        self.assertTrue(x["warnings"])
    def test_no_section(self):
        self.assertEqual(compare(ORIGINAL, UPDATED,"Z")["rows"],[])
    def test_validate_image(self):
        with self.assertRaisesRegex(ValueError,"PNG or JPEG"):
            ocr(b"not an image")

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--test",action="store_true")
    args=p.parse_args()
    if args.test:
        unittest.main(argv=["noticediff"],verbosity=2)
    else:
        with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as s:
            print(f"NoticeDiff is ready at http://127.0.0.1:{args.port}",flush=True)
            s.serve_forever()

