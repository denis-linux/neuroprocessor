import os, json, sqlite3, hashlib
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("procedural-memory")
DB = Path(os.environ.get("AGENT_MEMORY_DB", str(Path.home()/".local/share/neuroprocessor/memory.sqlite3")))
DB.parent.mkdir(parents=True, exist_ok=True)
model = None

def embed(text):
    global model
    if model is None:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu")
    return model.encode(text, normalize_embeddings=True).tolist()

def connect():
    db = sqlite3.connect(DB, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS knowledge (id TEXT PRIMARY KEY, kind TEXT, title TEXT, body TEXT, status TEXT, vector TEXT)")
    return db

@mcp.tool()
def submit_learning(kind: str, title: str, body: str) -> dict:
    """Store a candidate; never automatically approve arbitrary executable code."""
    if kind not in ("instruction", "tool", "error") or not title.strip() or not body.strip() or len(body)>20000:
        raise ValueError("Invalid record")
    key = hashlib.sha256((kind+"\0"+title+"\0"+body).encode()).hexdigest()
    vector = embed(title+" "+body[:1500])
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO knowledge VALUES (?,?,?,?,?,?)",(key,kind,title,body,"candidate",json.dumps(vector)))
    return {"id":key,"status":"candidate"}

@mcp.tool()
def search_knowledge(query: str, kind: str = "", limit: int = 4) -> list[dict]:
    """Search approved records by multilingual semantic similarity."""
    q=embed(query)
    with connect() as db:
        rows=db.execute("SELECT id,kind,title,body,vector FROM knowledge WHERE status='approved' AND (?='' OR kind=?)",(kind,kind)).fetchall()
    results=[]
    for key,k,title,body,v in rows:
        score=sum(a*b for a,b in zip(q,json.loads(v)))
        if score>=0.45:
            results.append(dict(id=key,kind=k,title=title,body=body,score=score))
    return sorted(results,key=lambda x:x["score"],reverse=True)[:max(1,min(limit,10))]

@mcp.tool()
def get_tool(record_id: str) -> dict:
    """Retrieve approved Python source; execution is handled separately."""
    with connect() as db:
        row=db.execute("SELECT title,body FROM knowledge WHERE id=? AND kind='tool' AND status='approved'",(record_id,)).fetchone()
    return dict(title=row[0],source=row[1]) if row else {}

if __name__=="__main__":
    import sys
    if len(sys.argv)>1:
        with connect() as db:
            if sys.argv[1]=="list":
                for row in db.execute("SELECT id,kind,title,status FROM knowledge"): print(*row)
            elif sys.argv[1]=="approve" and len(sys.argv)==3:
                db.execute("UPDATE knowledge SET status='approved' WHERE id=? AND kind!='tool'",(sys.argv[2],))
            else: raise SystemExit("Use list or approve ID; arbitrary tools cannot be approved here")
    else:
        mcp.run(transport="stdio")
