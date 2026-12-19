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
        self.env=patch.dict(os.environ,{'RUNNER_MODE':'local','OPENAI_API_KEY':'','ENTOR_ACCESS_CODE':''})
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
