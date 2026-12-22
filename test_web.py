import json, threading, unittest, urllib.request
from pathlib import Path
from noticediff import Handler, ThreadingHTTPServer
class WebTest(unittest.TestCase):
    def test_smoke(self):
        s=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        t=threading.Thread(target=s.serve_forever,daemon=True)
        t.start()
        base=f"http://127.0.0.1:{s.server_port}"
        def request(path, body=None):
            with urllib.request.urlopen(base+path,body,timeout=32) as r:
                return r.read()
        try:
            self.assertIn(b"<h1>NoticeDiff</h1>",request("/"))
            sources={}
            for f in ("old","new","cropped"):
                sources[f]=json.loads(request("/ocr",Path("samples/"+f+".png").read_bytes()))["text"]
            def compare(old,new):
                return json.loads(request("/compare",json.dumps(dict(old=old,new=new,section="A")).encode()))
            result=compare(sources["old"],sources["new"])
            self.assertEqual(result["rows"][0]["changes"],["Time: 14:00 → 15:00","Room: Lab 2 → Lab 4"])
            self.assertEqual(result["rows"][1]["status"],"Unchanged")
            result=compare(sources["old"],sources["cropped"])
            self.assertEqual(result["rows"][0]["status"],"Check source")
            self.assertEqual(result["rows"][0]["changes"],["Time: 14:00 → 15:00"])
            self.assertEqual(result["rows"][0]["reason"],"Unverified: room")
        finally:
            s.shutdown(); t.join(); s.server_close()
if __name__ == "__main__":
    unittest.main(verbosity=2)

