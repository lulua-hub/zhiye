import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import Library, retrieve

class Codes(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'isolated.db'
        self.db=Library(self.path)
        self.addCleanup(lambda:self.db.db.close())
        self.db.add('支付提示',['PAY-401 请重新登录'])
        self.doc=self.db.list()[0]['id']
        self.db.add('支付提示二',['PAY-4010 需要重新验证'])
    def test_exact(self):
        self.assertEqual([x['name'] for x in retrieve(self.db,'pay-401 怎么办')[1]],['支付提示'])
    def test_missing(self):
        self.assertFalse(retrieve(self.db,'PAY-402 请重新登录')[1])
    def test_scope(self):
        self.assertFalse(retrieve(self.db,'PAY-4010',self.doc)[1])
    def test_delete(self):
        self.db.remove(self.doc)
        self.assertFalse(retrieve(self.db,'PAY-401')[1])
        self.assertEqual(self.db.db.execute('select count(*) from code_index').fetchone()[0],1)
    def test_ambiguous(self):
        self.assertFalse(retrieve(self.db,'PAY-401 和 PAY-4010')[1])
    def test_migrate(self):
        with self.db.db:
            self.db.db.execute('delete from code_index')
            self.db.db.execute("delete from meta where key='codes_v2'")
        self.db.db.close()
        self.db=Library(self.path)
        self.assertTrue(retrieve(self.db,'PAY-401')[1])
    def test_rollback(self):
        with patch.object(self.db,'vector',side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.db.add('错误示例',['PAY-403'])
        self.assertFalse(self.db.db.execute("select 1 from code_index where code='PAY-403'").fetchone())
        self.assertNotIn('错误示例',[d['name'] for d in self.db.list()])
    def test_title_collision(self):
        self.db.add('PAY-404 处理说明',['PAY-405 重置连接','请联系技术支持'])
        self.assertEqual([r['page'] for r in retrieve(self.db,'PAY-404')[1]],[2])
        self.assertEqual([r['page'] for r in retrieve(self.db,'PAY-405')[1]],[1])
    def test_mixed_page(self):
        self.db.add('手册',['PAY-501 和 PAY-502 均需复核'])
        for key in ('PAY-501','PAY-502'):
            self.assertIn(key,retrieve(self.db,key)[1][0]['body'])

if __name__=='__main__':unittest.main()
