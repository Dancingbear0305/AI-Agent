import base64, io, json, unittest, urllib.request
from unittest.mock import patch
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
from http.server import ThreadingHTTPServer
import threading
import test_app
import app

class FeatureTests(unittest.TestCase):
    setUp=test_app.LabTests.setUp
    tearDown=test_app.LabTests.tearDown
    edit=test_app.LabTests.edit
    png=test_app.LabTests.png
    # Reuse isolated database lifecycle, not the old test cases.
    def stage(self,name,data):return app.post_api('/api/import/preview',{'actor':'小陳','filename':name,'data':base64.b64encode(data).decode()})
    def confirm(self,p,**extra):return app.post_api('/api/import/confirm',{'actor':'小陳','token':p['token'],'title':p['title'],'content':p['content'],'category':'ISP知識',**extra})
    def test_bulk_preview_confirm_dedup_and_category(self):
        preview=self.stage('ISP測試.txt','中華電信 線路申請規範'.encode())
        self.assertEqual(app.get_api('/api/knowledge',{})['total'],6)
        result=self.confirm(preview)
        detail=app.get_api('/api/knowledge/'+str(result['id']),{})
        self.assertEqual(detail['category'],'ISP知識');self.assertEqual(detail['files'][0]['filename'],'ISP測試.txt')
        self.assertEqual(detail['revisions'][0]['category'],'ISP知識')
        with self.assertRaises(app.Problem):self.confirm(preview)
        with self.assertRaises(app.Problem):self.stage('同內容.txt','中華電信 線路申請規範'.encode())
        self.assertEqual(app.get_api('/api/knowledge',{})['total'],7)
    def test_search_pagination_literal_wildcards(self):
        for i in range(24):app.post_api('/api/knowledge',{'actor':'小林','title':f'ISP測試{i}','tags':'ISP','content':'供應商異常處理','reason':'測試','category':'ISP知識'})
        result=app.get_api('/api/knowledge',{'q':['ISP 測試'],'category':['ISP知識']})
        self.assertEqual(result['matched'],24);self.assertEqual(len(result['items']),20)
        self.assertEqual(len(app.get_api('/api/knowledge',{'q':['ISP'],'page':['2']})['items']),4)
        self.assertEqual(app.get_api('/api/knowledge',{'q':['%']})['matched'],0)
        self.assertEqual(app.get_api('/api/knowledge',{'q':["' OR 1=1 --"]})['matched'],0)
        self.assertFalse(app.get_api('/api/state',{'light':['1']})['knowledge'])
    def test_docx_image_and_invalid_formats(self):
        doc=Document();doc.add_paragraph('機房 溫度規範');buf=io.BytesIO();doc.save(buf)
        preview=self.stage('機房.docx',buf.getvalue());self.assertIn('溫度',preview['content']);self.confirm(preview)
        image=self.stage('機房.png',base64.b64decode(self.png()));self.assertTrue(image['has_image']);result=self.confirm(image)
        detail=app.get_api('/api/knowledge/'+str(result['id']),{});self.assertEqual(len(detail['images']),1)
        for name,data in [('x.svg',b'<svg/>'),('bad.docx',b'bad'),('x.txt',b'\xff')]:
            with self.assertRaises(app.Problem):self.stage(name,data)
        writer=PdfWriter();page=writer.add_blank_page(width=300,height=300)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
        stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 10 20 Td (maintenance window) Tj ET');page[NameObject('/Contents')]=writer._add_object(stream)
        buf=io.BytesIO();writer.write(buf);self.assertIn('maintenance window',self.stage('text.pdf',buf.getvalue())['content'])
        pdf=PdfWriter();pdf.add_blank_page(width=100,height=100);buf=io.BytesIO();pdf.write(buf)
        with self.assertRaises(app.Problem):self.stage('scanned.pdf',buf.getvalue())
    def test_import_failure_is_atomic(self):
        p=self.stage('test.md',b'knowledge')
        with self.assertRaises(app.Problem):self.confirm(p,category='不存在')
        self.assertEqual(app.get_api('/api/knowledge',{})['total'],6)
        self.confirm(p)
    def test_category_revision_preserved(self):
        app.post_api('/api/categories',{'actor':'小林','name':'新分類'})
        d=app.get_api('/api/state',{})['knowledge'][0];self.edit(d,category='新分類')
        d=app.get_api('/api/knowledge/1',{});self.assertEqual(d['category'],'新分類');self.edit(d,category='機房知識')
        history=app.get_api('/api/knowledge/1',{})['revisions'];self.assertEqual(history[1]['category'],'新分類');self.assertEqual(history[0]['category'],'機房知識')

    def test_import_http_assets_and_original_download(self):
        data='原始檔案測試'.encode();preview=self.stage('檔案.txt',data);self.confirm(preview)
        server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            base=f'http://127.0.0.1:{server.server_port}'
            with urllib.request.urlopen(base+'/files/'+preview['token']) as response:
                self.assertEqual(response.read(),data);self.assertIn('attachment',response.headers['Content-Disposition'])
            for asset in ['/demo','/widget.js','/widget.css','/library.js','/demo.js','/demo.css','/demo-watermark.svg']:
                with urllib.request.urlopen(base+asset) as response:self.assertEqual(response.status,200)
            with urllib.request.urlopen(base+'/?mode=embed') as response:self.assertIn("frame-ancestors 'self'",response.headers['Content-Security-Policy'])
        finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
