"""Local no-cloud report MVP: python server.py [port] (localhost-only)."""
import json, sys
from ai_engine import configured, AIError
from llm_providers import provider_status, generate as generate_llm, ProviderError
from activities import ACTIVITIES
from ai_sessions import SessionStore
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from report_engine import generate as generate_report, apply_review, PROFILE_SCHEMA, REPORT_SCHEMA
BASE=Path(__file__).parent
STORE=SessionStore()
START=json.loads((BASE/'AI_Major_Clarity_Coach_Test03_Profile_v0.1.json').read_text(encoding='utf8'))

class Handler(BaseHTTPRequestHandler):
    def _json(self,data,code=200):
        body=json.dumps(data,ensure_ascii=False).encode('utf8');self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
    def _file(self,name,mime):
        p=BASE/'static'/name
        data=p.read_bytes();self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':return self._file('index.html','text/html; charset=utf-8')
        if path=='/static/app.js':return self._file('app.js','text/javascript; charset=utf-8')
        if path=='/static/ai.js':return self._file('ai.js','text/javascript; charset=utf-8')
        if path=='/api/sample-profile':return self._json(START)
        if path=='/api/activities':return self._json({'activities':list(ACTIVITIES.values())})
        if path=='/api/health':return self._json({'ok':True,'mode':'local pilot','llm_configured':configured(),'provider':provider_status()['provider'],'model':provider_status()['model'],'llm_called_in_this_request':False,'profile_review_mode':'demo/server-held sessions'})
        self._json({'error':'not_found'},404)
    def do_POST(self):
        try:
            sz=int(self.headers.get('Content-Length','0'))
            if sz>500000:raise ValueError('payload too large')
            body=json.loads(self.rfile.read(sz).decode('utf8'))
            path=urlparse(self.path).path
            if path=='/api/llm/check':
                if body.get('consent') is not True:raise ValueError('برای فراخوانی آزمایشی مدل، رضایت صریح لازم است.')
                if not configured():return self._json({'error':'ابتدا ارائه‌دهنده و کلید API را تنظیم کن.'},503)
                reply=generate_llm([{'role':'user','content':'فقط واژه «آماده» را به زبان فارسی بنویس.'}], timeout=20)
                status=provider_status()
                out={'success':True,'provider':status['provider'],'model':status['model'],'reply':reply[:150]}
            elif path=='/api/ai/start':
                if not configured():return self._json({'error':'مدل تنظیم نشده؛ Gemini / OpenRouter یا Ollama را مطابق README تنظیم کن.'},503)
                out=STORE.start()
            elif path=='/api/ai/reply':out=STORE.reply(body['session_id'],body['answer'])
            elif path=='/api/ai/retry-extraction':out=STORE.retry_extraction(body['session_id'])
            elif path=='/api/ai/stop':out=STORE.stop(body['session_id'])
            elif path=='/api/ai/review':out=STORE.review(body['session_id'],body['decisions'])
            elif path=='/api/ai/activity':out=STORE.do_activity(body['session_id'],body['activity_id'],body['answer'],body['reflection'])
            elif path=='/api/ai/challenge':out=STORE.challenge(body['session_id'],body['major'],body['supporting'],body['conflicting'],body['reflection'])
            elif path=='/api/ai/state':out=STORE.state(body['session_id'])
            elif path=='/api/report':out=generate_report(body)
            elif path=='/api/review':
                if body.get('profile',{}).get('review_completed'):raise ValueError('cannot edit already-finalized source in this demo')
                reviewed=apply_review(body['profile'],body['decisions'])
                out={'reviewed_profile':reviewed,'report':generate_report(reviewed)}
            else:return self._json({'error':'not_found'},404)
            self._json(out)
        except (AIError,ProviderError) as e:self._json({'error':str(e)},502)
        except (ValueError,KeyError,TypeError,json.JSONDecodeError) as e:self._json({'error':str(e)},400)
        except Exception as e:self._json({'error':'validation failed','detail':str(e)[:180]},422)
    def log_message(self,*args):pass

if __name__=='__main__':
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8765
    print(f'AI Major Clarity MVP: http://127.0.0.1:{port} / provider={provider_status()["provider"]}, configured={configured()}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
