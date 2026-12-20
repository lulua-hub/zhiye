"""End-to-end multipart update check on an isolated loopback port and temporary DB."""
import json, socket, tempfile, threading, time, unittest
from urllib import request, error
import uvicorn
import app
from knowledge import ROOT,Library

class Upload(unittest.TestCase):
    def test_update_api(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            url='http://127.0.0.1:'+str(sock.getsockname()[1])
            prev=app.lib
            app.lib=Library(folder+'/test.db')
            server=uvicorn.Server(uvicorn.Config(app.app,log_level='error'))
            worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
            worker.start()
            try:
                for _ in range(100):
                    if server.started:break
                    time.sleep(.02)
                self.assertTrue(server.started)
                local=request.build_opener(request.ProxyHandler({}))
                def call(path,number=None):
                    headers={'Host':'127.0.0.1:8766'}
                    data=None
                    if number:
                        content=(ROOT/'fixtures'/f'操作指南_v{number}.txt').read_bytes()
                        headers['Content-Type']='multipart/form-data; boundary=testfile'
                        data=b'--testfile\r\nContent-Disposition: form-data; name="file"; filename="guide.txt"\r\nContent-Type: text/plain\r\n\r\n'+content+b'\r\n--testfile--\r\n'
                    with local.open(request.Request(url+path,data,headers),timeout=10) as response:
                        return json.load(response)
                self.assertEqual(call('/upload',1)['count'],3)
                d=call('/library')['docs'][0]
                api=f"/library/{d['id']}/revision?version={d['version']}"
                preview=call(api,2)
                self.assertEqual((preview['reused'],preview['encoded'],preview['removed']),(2,1,1))
                self.assertEqual(call('/library')['docs'][0],d)
                path=api+'&confirm='+preview['digest']
                self.assertEqual(call(path,2),preview)
                self.assertFalse(app.lib.by_code('HELP-901','时限',d['id']))
                self.assertIn('48 小时',app.lib.by_code('HELP-902','时限',d['id'])[0]['body'])
                with self.assertRaises(error.HTTPError) as stale:call(path,2)
                self.assertEqual(stale.exception.code,409)
            finally:
                server.should_exit=True
                worker.join(5)
                app.lib.db.close()
                app.lib=prev
if __name__=='__main__':unittest.main()

