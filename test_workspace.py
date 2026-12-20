"""Behavioral checks in addition to the public document-ID benchmark."""
import re,unittest,sqlite3
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
import app
from knowledge import Library,ROOT
from retrieval import get_index
class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prev=app.bank
        app.bank=Library(ROOT/'regulations.db')
        cls.idx=get_index(app.bank)
    @classmethod
    def tearDownClass(cls):
        app.bank.db.close();app.bank=cls.prev
    def ask(self,q,**kw):
        return app.ask(app.Question(space='bank',q=q,**kw))
    def cited(self,r):
        return {v['code'] for v in r['refs'] if v.get('cited')}
    def test_approval(self):
        a=self.ask('成都工程款专户由谁终审，可以自动终审吗？')
        self.assertIn('成都分行公司金融运营部终审',a['answer'])
        self.assertNotIn('A06',self.cited(a))
        self.assertNotIn('系统自动终审',a['answer'])
    def test_explicit_draft(self):
        r=self.ask('成都工程款专户审批权限',scope=self.idx.code['A06'].id)
        self.assertFalse(self.cited(r))
        self.assertIn('没有可用',r['answer'])
    def test_legacy_change(self):
        for day,num,amount in [('2025-02-28','A05','200万元'),('2025-03-01','A02','300万元')]:
            r=self.ask('成都工程款专户的单笔额度是多少？',at=day)
            self.assertIn(num,self.cited(r))
            self.assertIn(amount,r['answer'])
    def test_active_supplement(self):
        r=self.ask('上海普通基本户的单笔和日累计支付额度是多少？',at='2025-04-15')
        self.assertTrue({'A10','A23'}<=self.cited(r))
        self.assertIn('调整为600万元',r['answer'])
        self.assertIn('调整为2500万元',r['answer'])
    def test_before_supplement(self):
        r=self.ask('2025年4月14日上海普通基本户的单笔和日累计额度是多少？')
        self.assertIn('500万元',r['answer']);self.assertNotIn('600万元',r['answer'])
        self.assertNotIn('A23',self.cited(r))
    def test_customer_segment(self):
        r=self.ask('上海小微企业基本户的单笔限额是多少？')
        self.assertIn('A12',self.cited(r));self.assertNotIn('A23',self.cited(r))
    def test_regions(self):
        r=self.ask('成都和上海工程款专户的支付限额分别是多少？')
        self.assertTrue({'A02','A03'}<=self.cited(r))
        self.assertTrue(all(x in r['answer'] for x in ['300万元','250万元']))
    def test_invalid_dates(self):
        with self.assertRaises(HTTPException):self.ask('2025年2月30日上海的额度')
        a=self.ask('对比2025年3月1日和2025年5月1日的额度')
        self.assertIn('多个日期',a['answer'])
    def test_replacement_day(self):
        self.assertEqual(self.idx.code['A35'].valid('2025-06-30'),'当时有效')
        self.assertEqual(self.idx.code['A35'].valid('2025-07-01'),'已失效')
        self.assertEqual(self.idx.code['A28'].valid('2025-04-01'),'有效')
    def test_unrelated(self):
        for q in ['上海明天天气如何','公司买车能申请政府补贴吗','员工年假天数','A999 资金专户']:
            self.assertFalse(self.ask(q)['refs'],q)
    def test_pdf_sources(self):
        docs=app.catalog('bank')['docs']
        self.assertEqual(len(docs),100)
        for s in docs:self.assertTrue(Path(app.pdf_source(s['doc']).path).is_file())
    def test_personal(self):
        db=Library(':memory:');self.addCleanup(db.db.close)
        with patch.object(app,'lib',db):
            db.add('青山门店',['青山门店的营业时间为早上八点到下午六点。'])
            db.add('朝阳门店',['朝阳门店的营业时间为九点到晚上十点。'])
            def check():return app.ask(app.Question(q='两家门店的营业时间分别是什么？',cross=True))
            r=check()
            self.assertEqual(len(r['refs']),2)
            self.assertIn('青山',r['answer']);self.assertIn('朝阳',r['answer'])
            db.remove(db.list()[0]['id'])
            self.assertNotIn('朝阳',check()['answer'])
    def test_quote_integrity(self):
        for q in ['上海普通基本户目前单笔和日累计支付额度是多少？','成都和上海工程款专户的支付限额分别是多少？','成都工程款专户新旧版本的额度有何区别？']:
            r=self.ask(q)
            for n in re.findall(r'\[(\d+)\]',r['answer']):
                h=r['refs'][int(n)-1]
                self.assertTrue(h['cited'])
                self.assertIn(h['body'],app.read_page(h['doc'],h['page'],'bank')['body'])
if __name__=='__main__':unittest.main()
