"""Temporary databases only. Count real embedding calls rather than estimating latency."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from knowledge import Library, RevisionConflict

class RevisionTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'scratch.db'
        self.lib=Library(self.path)
        self.addCleanup(lambda:self.lib.db.close())
        self.old=['HELP-101 保留资料','HELP-102 旧版规则','HELP-103 使用说明']
        self.lib.add('指南',self.old)
        entry=self.lib.list()[0]
        self.doc,self.v=entry['id'],entry['version']
    def commit(self,pages):
        result=self.lib.revise(self.doc,pages,self.v)
        return self.lib.revise(self.doc,pages,self.v,result['digest'])
    def test_reorder_and_replace(self):
        pages=[self.old[2],self.old[0],'HELP-104 新规则']
        with patch.object(self.lib,'vector',wraps=self.lib.vector) as encode:
            r=self.commit(pages)
            self.assertEqual((r['reused'],r['removed'],encode.call_count),(2,1,1))
        self.lib.db.close()
        self.lib=Library(self.path)
        self.assertEqual(self.lib.by_code('HELP-103','说明',self.doc)[0]['page'],1)
        self.assertFalse(self.lib.by_code('HELP-102','旧版',self.doc))
        self.assertTrue(self.lib.by_code('HELP-104','新规则',self.doc))
    def test_stale_preview(self):
        other=self.lib.revise(self.doc,['另一份'],self.v)
        self.commit(['已提交'])
        with self.assertRaises(RevisionConflict):
            self.lib.revise(self.doc,['另一份'],self.v,other['digest'])
    def test_changed_upload(self):
        with self.assertRaises(RevisionConflict):
            self.lib.revise(self.doc,['错误文件'],self.v,'wrong')
    def test_repeated_blocks(self):
        r=self.commit([self.old[0],self.old[0]])
        self.assertEqual((r['reused'],r['encoded'],r['removed']),(1,1,2))
        self.assertEqual([x['page'] for x in self.lib.by_code('HELP-101','资料',self.doc)],[1,2])
    def test_noop(self):
        with patch.object(self.lib,'vector',side_effect=AssertionError):
            self.assertTrue(self.commit(self.old)['unchanged'])
    def test_rollback(self):
        with patch.object(self.lib,'vector',side_effect=[self.lib.vector('模拟'),RuntimeError]):
            with self.assertRaises(RuntimeError):
                self.commit([self.old[2],'HELP-120 新增','HELP-121 失败'])
        self.assertEqual(self.lib.list()[0]['version'],self.v)
        self.assertEqual(self.lib.by_code('HELP-103','说明',self.doc)[0]['page'],3)
        self.assertFalse(self.lib.by_code('HELP-120','新增',self.doc))
        self.assertEqual(self.lib.db.execute('SELECT count(*) FROM vectors').fetchone()[0],15)
    def test_control(self):
        pages=['第%d页：帮助中心使用说明。'%i for i in range(1,21)]
        self.lib.add('操作手册',pages)
        d=self.lib.list()[0]
        pages[7]='第8页：文件上限更新为 30 MB。'
        with patch.object(self.lib,'vector',wraps=self.lib.vector) as encode:
            preview=self.lib.revise(d['id'],pages,d['version'])
            self.assertEqual(encode.call_count,0)
            self.lib.revise(d['id'],pages,d['version'],preview['digest'])
            incremental=encode.call_count
        other=Library(':memory:')
        self.addCleanup(other.db.close)
        with patch.object(other,'vector',wraps=other.vector) as encode:
            other.add('操作手册',pages)
            full=encode.call_count
        self.assertEqual((full,incremental),(20,1))
        query='文件上限是多少'
        def comparison(hits):
            return [{k:v for k,v in h.items() if k!='source_id'} for h in hits]
        self.assertEqual(comparison(self.lib.find(query,d['id'])),comparison(other.find(query,other.list()[0]['id'])))
        print('20 页模拟文档改 1 页，完整重建 / 增量更新向量调用：',full,incremental)
if __name__=='__main__':unittest.main()
