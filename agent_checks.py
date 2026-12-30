"""Run from the Compose image. No network or external model needed."""
import asyncio
import unittest
from unittest.mock import AsyncMock,patch
import httpx
import pipeline as p


class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_retry(self):
        with patch.object(p.asyncio,'sleep',new_callable=AsyncMock):
            call=AsyncMock(side_effect=[TimeoutError(),p.Incomplete(),42])
            self.assertEqual(await p.retry(call),42)
            call=AsyncMock(side_effect=TimeoutError())
            with self.assertRaises(TimeoutError):
                await p.retry(call)
            self.assertEqual(call.await_count,3)

    async def test_no_retry(self):
        for error in [asyncio.CancelledError(),httpx.HTTPStatusError('denied',request=None,response=httpx.Response(403))]:
            call=AsyncMock(side_effect=error)
            with self.assertRaises(type(error)):
                await p.retry(call)
            self.assertEqual(call.await_count,1)

    async def test_feedback(self):
        state=dict(question='保存期限',refs=['服务开放。保存期限为七天。'],draft='[1] 保存期限为一年。',flags=[],supported=False)
        self.assertEqual(p.decision(state),'correct')
        state.update(await p.correct(state))
        self.assertEqual(state['draft'],'[1] 保存期限为七天。')
        self.assertEqual(p.decision(state),'refuse')
        state.update(supported=True,flags=[])
        self.assertEqual(p.decision(state),'finalize')
        self.assertEqual(p.finish(state)['mode'],'extract')
        state.update(flags=['引用越界'])
        self.assertEqual(p.decision(state),'refuse')

    async def test_missing(self):
        self.assertFalse((await p.correct(dict(question='蜂蜜',refs=['数据库索引'])))['draft'])


if __name__=='__main__':
    unittest.main()
