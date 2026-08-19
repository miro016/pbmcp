#!/usr/bin/env python3
import json
import os
import random
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = int(os.getenv("PORT", "8000"))
API_KEY = os.getenv("API_KEY", "change-me")
DB_PATH = Path(os.getenv("DB_PATH", "/data/phonebook.db"))

FIRST = ["Emma", "Liam", "Olivia", "Noah", "Ava", "Elijah", "Mia", "Lucas", "Sofia", "Mateo", "Amelia", "Leo", "Nora", "Elias", "Lina", "Mila", "Jonas", "Ella", "Felix", "Clara"]
LAST = ["Smith", "Mueller", "Garcia", "Rossi", "Novak", "Martin", "Kowalski", "Schmidt", "Popov", "Andersson", "Silva", "Brown", "Weber", "Hoffmann", "Meyer", "Wagner", "Fischer", "Bauer", "Klein", "Wolf"]
STREETS = ["Oak Street", "Maple Avenue", "Pine Road", "Cedar Lane", "Park Street", "River Road", "Market Street", "Hill Lane", "Lake Avenue", "Garden Road"]
CITIES = ["Berlin", "Hamburg", "Munich", "Cologne", "Frankfurt", "Vienna", "Prague", "Warsaw", "Amsterdam", "Zurich"]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def seed():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, address TEXT NOT NULL)")
        if conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0] == 10000:
            return
        conn.execute("DELETE FROM contacts")
        rng = random.Random(1601)
        rows = []
        for i in range(1, 10001):
            name = f"{FIRST[(i - 1) % len(FIRST)]} {LAST[((i - 1) // len(FIRST)) % len(LAST)]} {i:05d}"
            phone = f"+49 30 {rng.randint(1000000, 9999999)}"
            address = f"{rng.randint(1, 240)} {rng.choice(STREETS)}, {rng.choice(CITIES)}"
            rows.append((i, name, phone, address))
        conn.executemany("INSERT INTO contacts VALUES (?, ?, ?, ?)", rows)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_contacts_name ON contacts(name)")


def search_contacts(query="", limit=20, offset=0):
    limit = max(1, min(int(limit), 100))
    offset = max(0, int(offset))
    pattern = f"%{query.strip()}%"
    with db() as conn:
        rows = conn.execute(
            "SELECT id, name, phone, address FROM contacts WHERE name LIKE ? OR phone LIKE ? OR address LIKE ? ORDER BY name LIMIT ? OFFSET ?",
            (pattern, pattern, pattern, limit, offset),
        ).fetchall()
        total = conn.execute(
            "SELECT COUNT(*) FROM contacts WHERE name LIKE ? OR phone LIKE ? OR address LIKE ?",
            (pattern, pattern, pattern),
        ).fetchone()[0]
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


TOOLS = [
    {"name": "search_phonebook", "description": "Search contacts by name, phone number, address, or city.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 100}, "offset": {"type": "integer", "minimum": 0}}, "required": ["query"]}},
    {"name": "get_contact", "description": "Get one contact by numeric ID.", "inputSchema": {"type": "object", "properties": {"id": {"type": "integer", "minimum": 1}}, "required": ["id"]}},
    {"name": "phonebook_stats", "description": "Return the total number of phonebook contacts.", "inputSchema": {"type": "object", "properties": {}}},
]


def mcp_result(req):
    method, params, rid = req.get("method"), req.get("params", {}), req.get("id")
    if method == "initialize":
        result = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {"listChanged": False}}, "serverInfo": {"name": "pbmcp", "version": "1.0.0"}}
    elif method == "notifications/initialized":
        return None
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        if name == "search_phonebook":
            data = search_contacts(args.get("query", ""), args.get("limit", 20), args.get("offset", 0))
        elif name == "get_contact":
            with db() as conn:
                row = conn.execute("SELECT id, name, phone, address FROM contacts WHERE id = ?", (args.get("id"),)).fetchone()
            data = dict(row) if row else {"error": "Contact not found"}
        elif name == "phonebook_stats":
            with db() as conn:
                data = {"total": conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "Unknown tool"}}
        result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}], "structuredContent": data}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        return self.headers.get("Authorization") == f"Bearer {API_KEY}"

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = Path(__file__).with_name("index.html").read_bytes()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        elif parsed.path == "/health":
            self.send_json({"status": "ok"})
        elif parsed.path == "/api/contacts":
            if not self.authorized(): return self.send_json({"error": "Unauthorized"}, 401)
            q = parse_qs(parsed.query)
            self.send_json(search_contacts(q.get("q", [""])[0], q.get("limit", [20])[0], q.get("offset", [0])[0]))
        else:
            self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        if urlparse(self.path).path != "/mcp": return self.send_json({"error": "Not found"}, 404)
        if not self.authorized(): return self.send_json({"error": "Unauthorized"}, 401)
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            response = mcp_result(req)
            if response is None:
                self.send_response(HTTPStatus.ACCEPTED); self.end_headers()
            else:
                self.send_json(response)
        except Exception as exc:
            self.send_json({"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}, 400)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    if API_KEY == "change-me": print("WARNING: API_KEY is using the insecure default value")
    seed()
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
