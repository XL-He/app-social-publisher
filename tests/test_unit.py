"""Zero-dependency offline unit tests safe to run in CI without vendor/ or browsers."""
from http.server import ThreadingHTTPServer
from pathlib import Path
import http.client
import json
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import engine as e
import manager as m


class OfflinePublisherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

        self.video = self.root / 'clip.mp4'
        self.video.write_bytes(b'fake-mp4-content')
        self.img1 = self.root / 'img1.png'
        self.img1.write_bytes(b'fake-png-1')
        self.img2 = self.root / 'img2.jpg'
        self.img2.write_bytes(b'fake-jpg-2')
        self.cover = self.root / 'cover.webp'
        self.cover.write_bytes(b'fake-cover')
        self.article = self.root / 'post.md'
        self.article.write_text('# 测试文章\n\n正文内容。\n', encoding='utf-8')

        self.data_dir = self.root / 'data'
        self.sau_dir = self.root / 'vendor' / 'sau'

        patches = [
            patch.object(m, 'DRAFT', self.data_dir / 'draft.json'),
            patch.object(m, 'CHECKS', self.data_dir / 'checked.json'),
            patch.object(m, 'HISTORY', self.data_dir / 'activity.json'),
            patch.object(e, 'DATA', self.data_dir),
            patch.object(e, 'PROFILE', self.data_dir / 'article-browser'),
            patch.object(e, 'CONFIG', self.data_dir / 'ws'),
            patch.object(e, 'SAU', self.sau_dir),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

        m.tickets.clear()
        self.addCleanup(m.tickets.clear)

    def make_payload(self, kind, platforms, **overrides):
        file_map = {
            'video': [str(self.video)],
            'note': [str(self.img1), str(self.img2)],
            'article': [str(self.article)],
        }
        payload = dict(
            kind=kind,
            files=file_map[kind],
            title='单元测试标题',
            body='测试正文内容',
            tags='#标签A, 标签B，#标签A',
            tid='17',
            cover=str(self.cover),
            targets=[dict(platform=p, account='main') for p in platforms],
        )
        payload.update(overrides)
        return payload

    def test_cookie_alias_validation(self):
        valid = e.cookie('douyin', '主号_01-test')
        self.assertEqual(valid.name, 'douyin_主号_01-test.json')

        for platform, alias in [
            ('unknown', 'main'),
            ('douyin', ''),
            ('douyin', '../escape'),
            ('douyin', 'a' * 33),
            ('douyin', 'has space'),
        ]:
            with self.assertRaises(e.Problem):
                e.cookie(platform, alias)

    def test_fileinfo_guards_paths_and_sensitive_dirs(self):
        with self.assertRaises(e.Problem):
            e.fileinfo('relative/video.mp4', 'video')
        with self.assertRaises(e.Problem):
            e.fileinfo(r'\\server\share\video.mp4', 'video')

        empty = self.root / 'empty.mp4'
        empty.write_bytes(b'')
        with self.assertRaises(e.Problem):
            e.fileinfo(str(empty), 'video')

        with self.assertRaises(e.Problem):
            e.fileinfo(str(self.article), 'video')

        secret_dir = e.SAU / 'cookies'
        secret_dir.mkdir(parents=True, exist_ok=True)
        leaked = secret_dir / 'stolen.png'
        leaked.write_bytes(b'secret')
        with self.assertRaises(e.Problem):
            e.fileinfo(str(leaked), 'note')

    def test_normalize_rules_and_limits(self):
        plan = e.normalize(self.make_payload('video', ['douyin', 'bilibili']))
        self.assertEqual(len(plan['targets']), 2)
        self.assertEqual(plan['targets'][0]['tags'], '标签A,标签B')
        self.assertEqual(plan['targets'][0]['tid'], '')
        self.assertEqual(plan['targets'][1]['tid'], '17')

        # Duplicate image in note
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload('note', ['douyin'], files=[str(self.img1), str(self.img1)]))

        # Case-insensitive duplicate target
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload(
                'video',
                [],
                targets=[
                    {'platform': 'douyin', 'account': 'Main'},
                    {'platform': 'douyin', 'account': 'main'},
                ],
            ))

        # Xiaohongshu title limit (20 chars) and tag limit (10 tags)
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload('video', ['xiaohongshu'], title='超' * 21))
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload(
                'video',
                ['xiaohongshu'],
                tags=','.join(f't{i}' for i in range(11)),
            ))

        # Bilibili requires numeric tid, body, and tags
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload('video', ['bilibili'], tid='0'))
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload('video', ['bilibili'], body=''))

    def test_article_inline_images_and_change_detection(self):
        pic = self.root / 'inline.png'
        pic.write_bytes(b'original-image')
        self.article.write_text(
            '![local](inline.png)\n'
            '![remote](https://example.com/a.png)\n'
            '<img src="data:image/png;base64,AA==">\n',
            encoding='utf-8',
        )
        plan = e.normalize(self.make_payload('article', ['zhihu']))
        self.assertEqual(len(plan['inline']), 1)
        self.assertEqual(Path(plan['inline'][0]['path']), pic.resolve())

        e.unchanged(plan)
        pic.write_bytes(b'modified-image-with-different-length')
        with self.assertRaises(e.Problem):
            e.unchanged(plan)

        # UNC image reference rejected
        self.article.write_text(r'![unc](\\host\share\pic.png)', encoding='utf-8')
        with self.assertRaises(e.Problem):
            e.normalize(self.make_payload('article', ['zhihu']))

    def test_command_builders(self):
        video_plan = e.normalize(self.make_payload('video', ['bilibili']))
        v_cmd = e.command(video_plan, video_plan['targets'][0])
        self.assertIn('upload-video', v_cmd)
        self.assertIn('--thumbnail', v_cmd)
        self.assertIn('--tid', v_cmd)

        note_plan = e.normalize(self.make_payload('note', ['xiaohongshu']))
        n_cmd = e.command(note_plan, note_plan['targets'][0])
        self.assertIn('upload-note', n_cmd)
        self.assertIn('--images', n_cmd)

        art_plan = e.normalize(self.make_payload('article', ['weixin']))
        a_cmd = e.command(art_plan, art_plan['targets'][0])
        self.assertEqual(a_cmd[:4], ['sync', str(self.article.resolve()), '-p', 'weixin'])
        self.assertIn('--cover', a_cmd)

    def test_submit_binding_and_session_guards(self):
        art_plan = e.normalize(self.make_payload('article', ['zhihu']))
        target = art_plan['targets'][0]
        target.update(identity='AuthorA', binding='hash-1')

        with patch.object(e, 'verify_article', return_value=('AuthorA', 'hash-2')), patch.object(e, 'ws') as ws_mock:
            with self.assertRaises(e.Problem):
                e.submit(art_plan, target)
            ws_mock.assert_not_called()

        with (
            patch.object(e, 'verify_article', return_value=('AuthorA', 'hash-1')),
            patch.object(e, 'ws', return_value={'results': [{'platform': 'zhihu', 'success': True, 'draftOnly': True}]}),
        ):
            self.assertEqual(e.submit(art_plan, target), '已存草稿')

        # Video cookie mtime mismatch blocks execution
        cookie_file = e.cookie('douyin', 'main')
        cookie_file.parent.mkdir(parents=True, exist_ok=True)
        cookie_file.write_text('{}', encoding='utf-8')
        vid_plan = e.normalize(self.make_payload('video', ['douyin']))
        vid_plan['targets'][0]['session'] = cookie_file.stat().st_mtime_ns - 1
        with patch.object(e, 'call') as call_mock:
            with self.assertRaises(e.Problem):
                e.submit(vid_plan, vid_plan['targets'][0])
            call_mock.assert_not_called()

    def test_recover_marks_interrupted_jobs(self):
        m.write(
            m.HISTORY,
            [
                {
                    'id': 'job1',
                    'at': '12-22 10:00',
                    'kind': 'video',
                    'running': True,
                    'items': [
                        {'label': '抖音 · main', 'title': 'A', 'result': '进行中'},
                        {'label': '快手 · main', 'title': 'A', 'result': '排队中'},
                    ],
                }
            ],
        )
        m.recover()
        rows = m.read(m.HISTORY, [])
        self.assertFalse(rows[0]['running'])
        self.assertEqual(rows[0]['items'][0]['result'], '意外中断，请先查平台')
        self.assertEqual(rows[0]['items'][1]['result'], '未执行')

    def test_ticket_lifecycle_duplicate_and_replay_protection(self):
        cookie_file = e.cookie('douyin', 'main')
        cookie_file.parent.mkdir(parents=True, exist_ok=True)
        cookie_file.write_text('{}', encoding='utf-8')

        raw = self.make_payload('video', ['douyin'])
        first = m.prepare(raw)
        second = m.prepare(raw)
        self.assertFalse(first['issues'])
        self.assertFalse(first['repeat'])

        with self.assertRaises(e.Problem):
            m.dispatch(first['ticket'], 'draft')

        with patch.object(e, 'call', return_value=(0, 'video upload submitted: ok')) as call_mock:
            m.dispatch(first['ticket'], 'publish')
            self.assertTrue(m.work_lock.acquire(timeout=4))
            m.work_lock.release()
            self.assertEqual(call_mock.call_count, 1)

            # Reusing consumed ticket fails
            with self.assertRaises(e.Problem):
                m.dispatch(first['ticket'], 'publish')
            # Second ticket prepared before history existed now hits duplicate guard
            with self.assertRaises(e.Problem):
                m.dispatch(second['ticket'], 'publish')

            # Fresh ticket flags repeat=True and allows explicit repeat confirmation
            third = m.prepare(raw)
            self.assertTrue(third['repeat'])
            with self.assertRaises(e.Problem):
                m.dispatch(third['ticket'], 'publish', repeat=False)
            m.dispatch(third['ticket'], 'publish', repeat=True)
            self.assertTrue(m.work_lock.acquire(timeout=4))
            m.work_lock.release()
            self.assertEqual(call_mock.call_count, 2)

        # Expired ticket rejected
        fourth = m.prepare(raw)
        _, plan, res = m.tickets[fourth['ticket']]
        m.tickets[fourth['ticket']] = (time.time() - 1, plan, res)
        with self.assertRaises(e.Problem):
            m.get_ticket(fourth['ticket'])

    def test_http_security_headers_and_draft_roundtrip(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), m.Handler)
        port = server.server_address[1]
        host = f'127.0.0.1:{port}'
        origin = f'http://{host}'
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=2)))

        with patch.object(m, 'HOST', host), patch.object(m, 'ORIGIN', origin):
            # Health check & security headers
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=4)
            self.addCleanup(conn.close)
            conn.request('GET', '/health', headers={'Host': host})
            resp = conn.getresponse()
            body = json.loads(resp.read())
            self.assertEqual(resp.status, 200)
            self.assertEqual(body, {'app': 'social-publish-local'})
            self.assertEqual(resp.getheader('Cache-Control'), 'no-store')
            self.assertEqual(resp.getheader('X-Content-Type-Options'), 'nosniff')
            self.assertIn("default-src 'self'", resp.getheader('Content-Security-Policy'))

            # Wrong Host rejected
            conn.request('GET', '/health', headers={'Host': 'evil.local'})
            self.assertEqual(conn.getresponse().status, 403)
            conn.close()

            # Cross-origin POST rejected
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=4)
            conn.request(
                'POST',
                '/api/state',
                b'{}',
                {
                    'Host': host,
                    'Origin': 'https://example.com',
                    'X-Publisher': m.SESSION,
                    'Content-Type': 'application/json',
                },
            )
            self.assertEqual(conn.getresponse().status, 403)
            conn.close()

            # Valid session POST save/load auto-creates data/ directory
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=4)
            headers = {
                'Host': host,
                'Origin': origin,
                'X-Publisher': m.SESSION,
                'Content-Type': 'application/json',
            }
            draft_payload = {'kind': 'article', 'title': '草稿测试', 'files': [], 'targets': []}
            conn.request('POST', '/api/save', json.dumps(draft_payload).encode('utf-8'), headers)
            save_resp = conn.getresponse()
            self.assertEqual(save_resp.status, 200)
            self.assertEqual(json.loads(save_resp.read()), {'saved': True})

            conn.request('POST', '/api/load', b'{}', headers)
            load_resp = conn.getresponse()
            self.assertEqual(load_resp.status, 200)
            self.assertEqual(json.loads(load_resp.read()), draft_payload)
            conn.close()

    def test_launch_script_uses_relative_directory(self):
        script = (ROOT / 'launch.cmd').read_text(encoding='utf-8')
        self.assertIn('%~dp0', script)
        self.assertNotRegex(script, r'(?i)cd\s+/d\s+"?[a-z]:\\')


if __name__ == '__main__':
    unittest.main(verbosity=2)
