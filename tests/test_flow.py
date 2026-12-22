"""No live accounts or publishing. Only parsing, dry-runs and stubbed transitions."""
from pathlib import Path
import sys, os, time, json, unittest, tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine as e
import manager as m

class Publisher(unittest.TestCase):
    def setUp(self):
        (e.ROOT/'work/tmp').mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=e.ROOT/'work/tmp')
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for attr in ['DRAFT','CHECKS','HISTORY']:
            override=patch.object(m,attr,self.root/(attr+'.json'))
            override.start();self.addCleanup(override.stop)
        self.files=e.SAU/'videos'
        self.article=self.root/'文章.md'
        self.article.write_text('# 中文标题\n\n本机测试。\n','utf8')
        m.tickets.clear()

    def payload(self,k,platforms):
        files={'video':[self.files/'demo.mp4'],'note':[self.files/'demo1.png',self.files/'demo2.png'],'article':[self.article]}
        return dict(kind=k,files=list(map(str,files[k])),title='预检演示',body='检查',tags='测试,本地',tid=1,
                    cover=str(self.files/'demo.png'),targets=[dict(platform=p,account='demo') for p in platforms])

    def test_parsers(self):
        import sau_cli
        parser=sau_cli.build_parser()
        for k in ['video','note']:
            plan=e.normalize(self.payload(k,e.TYPES[k]))
            for t in plan['targets']:
                p=t['platform']
                for command in [e.command(plan,t),e.sau(p,'login','demo'),e.sau(p,'check','demo')]:
                    args=parser.parse_args(command[3:])
                    self.assertEqual(args.account,'demo')
                    self.assertEqual(args.platform,p)
                    if args.action.startswith('upload'):
                        self.assertEqual(args.title,t['title'])
                        if k=='note':self.assertEqual(len(args.images),2)

    def test_real_ws_local_preview(self):
        plan=e.normalize(self.payload('article',e.TYPES['article']))
        e.local_check(plan)

    def test_article_source_change(self):
        img=self.root/'pic.png'
        img.write_bytes((self.files/'demo.png').read_bytes())
        self.article.write_text('![图片](pic.png)','utf8')
        plan=e.normalize(self.payload('article',['zhihu']))
        self.assertEqual(len(plan['inline']),1)
        img.write_bytes(b'changed')
        with self.assertRaises(e.Problem):e.unchanged(plan)
        self.article.write_text('![图片](missing.png)','utf8')
        with self.assertRaises(e.Problem):e.normalize(self.payload('article',['zhihu']))

    def test_wrong_account(self):
        plan=e.normalize(self.payload('article',['zhihu']))
        t=plan['targets'][0]
        t.update(identity='本地昵称',binding='1')
        with patch.object(e,'verify_article',return_value=('本地昵称','2')),patch.object(e,'ws') as remote:
            with self.assertRaises(e.Problem):e.submit(plan,t)
            remote.assert_not_called()
        with patch.object(e,'verify_article',return_value=('本地昵称','1')),patch.object(e,'ws',return_value={'results':[{'platform':'zhihu','success':True,'draftOnly':True}]}):
            self.assertEqual(e.submit(plan,t),'已存草稿')

    def test_alias_limits_and_missing_login(self):
        for k,sites in [('note',['bilibili']),('video',[]),('video',['douyin','douyin']),('article',['tencent'])]:
            with self.assertRaises(e.Problem):e.normalize(self.payload(k,sites))
        with self.assertRaises(e.Problem): e.cookie('douyin','../../other')
        with patch.object(e,'cookie',return_value=self.root/'none.json'):
            r=m.prepare(self.payload('video',['douyin']))
            self.assertTrue(r['issues'])
            with self.assertRaises(e.Problem):m.dispatch(r['ticket'],'publish')

    def test_simulated_batch_and_replay(self):
        f=self.root/'stub.json'
        f.write_text('{}')
        raw=self.payload('video',['douyin','xiaohongshu'])
        raw['targets'][1].update(title='单独标题')
        m.route('save',raw)
        self.assertEqual(m.route('load',{}),raw)
        with patch.object(e,'cookie',return_value=f),patch.object(e,'call',side_effect=[(0,'video upload submitted: '),(1,'')]) as sp:
            a=m.prepare(raw);b=m.prepare(raw)
            with self.assertRaises(e.Problem):m.dispatch(a['ticket'],'draft')
            m.dispatch(a['ticket'],'publish')
            self.assertTrue(m.work_lock.acquire(timeout=4));m.work_lock.release()
            self.assertEqual(sp.call_count,2)
            items=m.read(m.HISTORY,[])[0]['items']
            self.assertIn('已提交',items[0]['result'])
            self.assertIn('未确认',items[1]['result'])
            self.assertEqual(items[1]['title'],'单独标题')
            with self.assertRaises(e.Problem):m.dispatch(a['ticket'],'publish')
            with self.assertRaises(e.Problem):m.dispatch(b['ticket'],'publish')
            self.assertTrue(m.prepare(raw)['repeat'])
            self.assertEqual(sp.call_count,2)

    def test_block_wrong_origin(self):
        import http.client
        h=http.client.HTTPConnection(m.HOST,timeout=4)
        h.request('POST','/api/state',b'{}',{'Origin':'https://example.com','Content-Type':'application/json'})
        self.assertEqual(h.getresponse().status,403)
        h.close()
        self.assertTrue(m.request('state')['installed'])

if __name__=='__main__':unittest.main(verbosity=2)
