import json, os, shutil, unittest
from io import BytesIO
from unittest.mock import patch
import app

class EntorTests(unittest.TestCase):
    def call(self,path, payload=None, code=None, remote='127.0.0.1'):
        data=json.dumps(payload).encode() if payload is not None else b''
        env={'PATH_INFO':path,'REQUEST_METHOD':'POST' if payload is not None else 'GET','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(data)),'wsgi.input':BytesIO(data),'REMOTE_ADDR':remote,'HTTP_X_ENTOR_CODE':code or ''}
        status=[]
        raw=b''.join(app.application(env,lambda s,h:status.append(s)))
        return status[0],raw
    def setUp(self):
        self.env=patch.dict(os.environ,{'RUNNER_MODE':'local','OPENAI_API_KEY':'','GEMINI_API_KEY':'','ENTOR_ACCESS_CODE':''})
        self.env.start();self.local=patch.object(app,'LOCAL_LAUNCH',True);self.local.start()
    def tearDown(self): self.local.stop();self.env.stop()
    def run_api(self,lang,source,stdin='',expected=None):
        s,b=self.call('/api/run',{'language':lang,'code':source,'stdin':stdin,'expected':expected});self.assertEqual(s,'200 OK');return json.loads(b)
    def test_python_pass(self):
        r=self.run_api('python','print(sum(map(int,input().split())))','1 4 2 8','15');self.assertEqual(r['stdout'].strip(),'15');self.assertTrue(r['test'])
    def test_python_failure(self):
        self.assertFalse(self.run_api('python','print(2)',expected='3')['test']);self.assertEqual(self.run_api('python','raise ValueError("bad")')['status'],'runtime_error')
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'),'JDK missing')
    def test_java_pass_and_compile_error(self):
        code='import java.util.Scanner; public class Main {public static void main(String[] args){Scanner s=new Scanner(System.in); System.out.println(s.nextInt()+s.nextInt());}}'
        r=self.run_api('java',code,'7 8','15');self.assertTrue(r['test']);self.assertEqual(self.run_api('java','public class Main { broken }')['status'],'compile_error')
    def test_review(self):
        s,b=self.call('/api/review',{'language':'python','code':'for x in range(4):\n for y in range(4):\n  print(x,y)'});r=json.loads(b);self.assertEqual(r['mode'],'static');self.assertEqual(len(r['agents']),3);self.assertIn('Nested loops',r['agents'][1]['text'])
        self.assertEqual(len(r['round1']),3);self.assertEqual(r['debate'],[]);self.assertEqual(r['verdict']['source'],'rules');self.assertTrue(r['verdict']['fix_list'])
    def fake_gemini(self, round1, debate, nexus):
        def handler(url, payload=None, headers=None, timeout=15):
            self.assertEqual(payload['generationConfig']['responseMimeType'],'application/json')
            role = payload['systemInstruction']['parts'][0]['text']
            r = nexus if role.startswith('You are Entor Nexus') else debate(role) if 'round 2' in role else round1(role)
            if isinstance(r, Exception): raise r
            return {'candidates':[{'content':{'parts':[{'text':r if isinstance(r,str) else json.dumps(r)}]}}]}
        return handler
    def review_with(self, handler, code='x = 1\nprint(x)'):
        with patch.dict(os.environ,{'GEMINI_API_KEY':'test-key'}),patch.object(app,'http_json',side_effect=handler):
            s,b=self.call('/api/review',{'language':'python','code':code});self.assertEqual(s,'200 OK');return json.loads(b)
    def test_review_convergence(self):
        def round1(role):
            name=next(n for n,_ in app.AGENTS if f'Entor {n}.' in role)
            return {'findings':[{'issue':name+' issue','line':999 if name=='Mentor' else 2,'severity':'high' if name=='Debugger' else 'critical','confidence':5,'fix':'Do x'}]}
        def debate(role):
            if 'Entor Debugger' in role: return {'stances':[{'target':'O1','stance':'challenge','reason':'Input is tiny'},{'target':'M1','stance':'agree'},{'target':'Z9','stance':'agree'},{'stance':'add','finding':{'issue':'Empty input crashes','line':1,'severity':'high','confidence':0.7}}]}
            return {'stances':[{'target':'D1','stance':'agree','reason':''}]}
        nexus={'agreed_issues':[{'issue':'Debugger issue','severity':'high','ids':['D1','bogus']}],'disputed_issues':[{'issue':'Optimizer issue','for':'Slow','against':'Input is tiny','ids':['O1']}],'fix_list':[{'priority':2,'issue':'Second','fix':'b'},{'priority':1,'issue':'First','fix':'a','ids':['D+1']}],'summary':'Fix D1 first.'}
        r=self.review_with(self.fake_gemini(round1,debate,nexus))
        self.assertEqual(r['mode'],'ai');self.assertEqual(r['summary'],'Fix D1 first.');self.assertIn('[HIGH, line 2]',r['agents'][0]['text'])
        o1,m1=r['round1'][1]['findings'][0],r['round1'][2]['findings'][0]
        self.assertEqual((o1['id'],o1['severity'],o1['confidence']),('O1','medium',1.0));self.assertEqual(m1['line'],0)
        stances=r['debate'][0]['stances'];self.assertNotIn('Z9',[s['target'] for s in stances]);self.assertEqual(stances[-1]['finding']['id'],'D+1')
        v=r['verdict'];self.assertEqual(v['source'],'ai');self.assertEqual(v['agreed_issues'][0]['ids'],['D1']);self.assertEqual([f['issue'] for f in v['fix_list']],['First','Second']);self.assertEqual(v['fix_list'][0]['ids'],['D+1'])
    def test_review_fallbacks(self):
        def round1(role):
            if 'Entor Optimizer.' in role: return 'this is not json'
            return {'findings':[{'issue':'Low thing','line':1,'severity':'low','confidence':0.4},{'issue':'High thing','line':2,'severity':'high','confidence':0.9}]}
        r=self.review_with(self.fake_gemini(round1,lambda role:ValueError('down'),RuntimeError('down')),'for x in range(3):\n    for y in range(3):\n        print(x,y)')
        self.assertEqual(r['mode'],'mixed');self.assertEqual(r['round1'][1]['source'],'static');self.assertIn('Nested loops',r['agents'][1]['text'])
        self.assertEqual({d['source'] for d in r['debate']},{'unavailable'});self.assertEqual(r['verdict']['source'],'rules')
        self.assertEqual(r['verdict']['fix_list'][0]['issue'],'High thing');self.assertTrue(r['summary'])
    def test_access_and_local_restriction(self):
        payload={'language':'python','code':'print(1)'}
        with patch.dict(os.environ,{'ENTOR_ACCESS_CODE':'secret'}):
            self.assertTrue(self.call('/api/run',payload)[0].startswith('401'));self.assertTrue(self.call('/api/run',payload,'secret',remote='10.0.0.1')[0].startswith('403'))
        with patch.object(app,'LOCAL_LAUNCH',False): self.assertEqual(self.run_api('python','print(1)')['status'],'unavailable')
    def test_remote_mock(self):
        with patch.dict(os.environ,{'RUNNER_MODE':'judge0','JUDGE0_URL':'https://example.invalid'}),patch.object(app.time,'sleep'),patch.object(app,'http_json',side_effect=[{'token':'abc-123'},{'status':{'id':3},'stdout':app.b64('15\n'),'time':'0.02'}]):
            self.assertTrue(self.run_api('python','print(15)',expected='15')['test'])
    def explain(self, run, code='x = 1\nprint(x)', lang='python', expected=None):
        s,b=self.call('/api/explain',{'language':lang,'code':code,'run':run,'expected':expected});self.assertEqual(s,'200 OK');return json.loads(b)['explanation']
    def test_parse_python_errors(self):
        tb='Traceback (most recent call last):\n  File "C:\\tmp\\entor-x\\main.py", line 8, in <module>\n    nums = list(map(int, input().split()))\nEOFError: EOF when reading a line'
        self.assertEqual(app.parse_error('python',{'stderr':tb}),{'type':'EOFError','message':'EOF when reading a line','line':8})
        syn='  File "/box/script.py", line 3\n    def f(\n         ^\nSyntaxError: \'(\' was never closed'
        p=app.parse_error('python',{'stderr':syn});self.assertEqual((p['type'],p['line']),('SyntaxError',3))
        lib='Traceback (most recent call last):\n  File "/t/main.py", line 2, in <module>\n    json.loads("x")\n  File "/usr/lib/python3.11/json/__init__.py", line 346, in loads\njson.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)'
        p=app.parse_error('python',{'stderr':lib});self.assertEqual((p['type'],p['line']),('JSONDecodeError',2))
        self.assertIsNone(app.parse_error('python',{'stderr':''}))
    def test_parse_java_errors(self):
        self.assertEqual(app.parse_error('java',{'stderr':"Main.java:5: error: ';' expected\n        int x = 1\n                 ^\n1 error"}),{'type':'CompileError','message':"';' expected",'line':5})
        rt='Exception in thread "main" java.util.NoSuchElementException\n\tat java.base/java.util.Scanner.throwFor(Scanner.java:937)\n\tat java.base/java.util.Scanner.nextInt(Scanner.java:2258)\n\tat Main.main(Main.java:7)'
        self.assertEqual(app.parse_error('java',{'stderr':rt}),{'type':'NoSuchElementException','message':'','line':7})
        self.assertIsNone(app.parse_error('java',{'stderr':''}))
    def test_explain_rules_endpoint(self):
        x=self.explain({'status':'runtime_error','stdout':'','stderr':'Traceback (most recent call last):\n  File "/t/main.py", line 1, in <module>\nValueError: invalid literal for int() with base 10: \'1 4\''},code='print(int(input()))')
        self.assertEqual((x['kind'],x['error'],x['line'],x['source']),('runtime_error','ValueError',1,'rules'));self.assertIn('whole number',x['what'])
        self.assertIn('missing its semicolon',self.explain({'status':'compile_error','stderr':"Main.java:1: error: ';' expected"},code='class Main{}',lang='java')['what'])
        self.assertEqual(self.explain({'status':'timeout','stderr':'Execution exceeded 5 seconds.'})['kind'],'timeout')
        self.assertIn('spacing',self.explain({'status':'ok','stdout':'1  2\n','test':False},expected='1 2')['what'])
        self.assertIn('formatted',self.explain({'status':'ok','stdout':'15.0\n','test':False},expected='15')['what'])
        self.assertIn('line 2',self.explain({'status':'ok','stdout':'a\nb\n','test':False},expected='a\nc')['what'])
        self.assertIn('printed nothing',self.explain({'status':'ok','stdout':'','test':False},expected='15')['what'])
        self.assertIsNone(self.explain({'status':'ok','stdout':'1','test':True},expected='1'))
        self.assertTrue(self.call('/api/explain',{'language':'python','code':'x','run':'nope'})[0].startswith('400'))
    def test_explain_real_python_run(self):
        code='x = int(input())\nprint(x)';r=self.run_api('python',code)
        x=self.explain({k:r[k] for k in ('status','stdout','stderr','test')},code=code)
        self.assertEqual((x['error'],x['line']),('EOFError',1))
        s,b=self.call('/api/review',{'language':'python','code':code,'last_run':r});f=json.loads(b)['round1'][0]['findings'][0]
        self.assertEqual(f['line'],1);self.assertIn('EOFError on line 1',f['issue'])
    def test_explain_ai_and_fallback(self):
        run={'status':'runtime_error','stderr':'Traceback (most recent call last):\n  File "/t/main.py", line 2, in <module>\nZeroDivisionError: division by zero'}
        def good(url,payload=None,headers=None,timeout=15):
            self.assertIn('Entor Mentor explaining',payload['systemInstruction']['parts'][0]['text'])
            return {'candidates':[{'content':{'parts':[{'text':json.dumps({'what':'Dividing by len(n) fails when n is empty','line':99,'why':'No numbers were given','hint':'What should an empty list print?','concept':'Edge cases'})}]}}]}
        with patch.dict(os.environ,{'GEMINI_API_KEY':'k'}),patch.object(app,'http_json',side_effect=good): x=self.explain(run,code='n=[]\nprint(1/len(n))')
        self.assertEqual((x['source'],x['line'],x['error']),('ai',2,'ZeroDivisionError'));self.assertIn('empty',x['what'])
        bad=lambda *a,**k:{'candidates':[{'content':{'parts':[{'text':'not json'}]}}]}
        with patch.dict(os.environ,{'GEMINI_API_KEY':'k'}),patch.object(app,'http_json',side_effect=bad): x=self.explain(run,code='n=[]\nprint(1/len(n))')
        self.assertEqual(x['source'],'rules');self.assertIn('zero',x['what'])
    def test_http_assets(self):
        self.assertIn(b'Entor Studio',self.call('/')[1]);self.assertTrue(self.call('/style.css')[0].startswith('200'));self.assertTrue(self.call('/app.js')[0].startswith('200'))

if __name__=='__main__': unittest.main()
