import sys
import unittest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        params = StdioServerParameters(command=sys.executable, args=["-B", "server.py"])
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            self.assertEqual({t.name for t in tools}, {"audit_url","audit_html"})
            self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
            url = "https://example.com/"
            result = await session.call_tool("audit_html", {"html":"<title>Example</title>", "url":url})
            self.assertFalse(result.isError)
            self.assertIn("Example", result.content[0].text)
            denied = await session.call_tool("audit_url", {"url":url})
            self.assertTrue(denied.isError)
