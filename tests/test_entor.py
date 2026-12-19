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
    def test_http_assets(self):
        self.assertIn(b'Entor Studio',self.call('/')[1]);self.assertTrue(self.call('/style.css')[0].startswith('200'));self.assertTrue(self.call('/app.js')[0].startswith('200'))

if __name__=='__main__': unittest.main()
