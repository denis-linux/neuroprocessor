import asyncio, json, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def request(name, args):
    params=StdioServerParameters(command=sys.executable,args=[str(Path(__file__).with_name("memory_server.py"))])
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            result=await session.call_tool(name,args)
            if result.isError: raise RuntimeError(str(result.content))
            if result.structuredContent is not None:
                value=result.structuredContent
                return value.get("result",value) if isinstance(value,dict) else value
            values=[json.loads(c.text) for c in result.content if c.type=="text"]
            return values[0] if len(values)==1 else values

def call(name, **args):
    return asyncio.run(request(name,args))

def context(task,kind):
    rows=call("search_knowledge",query=task,kind=kind)
    if isinstance(rows,dict): rows=[rows]
    return "\n".join(r["body"] for r in rows if isinstance(r,dict) and "body" in r)[:6000]
