"""V0.034 private browser lobby relay; run with python server.py."""
import json, os, secrets, time
from pathlib import Path
from aiohttp import web, WSMsgType
ROOT=Path(__file__).resolve().parent
VERSION='0.034'
ALPHABET='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
rooms={}
clients=set()
async def index(request):
    return web.FileResponse(ROOT/'index.html',headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})
async def health(request):
    return web.json_response({'ok':True,'version':VERSION})
async def send(ws,data):
    if ws is not None and not ws.closed:
        try: await ws.send_json(data,dumps=lambda v:json.dumps(v,separators=(',',':')))
        except (ConnectionError,RuntimeError): pass
async def websocket(request):
    if len(clients)>=160: raise web.HTTPServiceUnavailable(text='Relay full')
    origin=request.headers.get('Origin')
    if origin not in (None,'null',f'https://{request.host}',f'http://{request.host}'):
        raise web.HTTPForbidden(text='Open the hosted game URL')
    ws=web.WebSocketResponse(heartbeat=25,max_msg_size=512*1024,compress=True)
    await ws.prepare(request); clients.add(ws)
    room=code=role=None
    rate_start=time.monotonic(); count=0
    try:
        async for msg in ws:
            if msg.type!=WSMsgType.TEXT: continue
            now=time.monotonic()
            if now-rate_start>=1: rate_start,count=now,0
            count+=1
            if count>120:
                await ws.close(code=1008,message=b'Rate limit'); break
            try:
                d=json.loads(msg.data)
                if not isinstance(d,dict): continue
            except ValueError: continue
            kind=d.get('type')
            if not room:
                if kind not in ('create','join') or d.get('version')!=VERSION:
                    await send(ws,{'type':'error','message':'Create or join using V0.034.'}); continue
                char=d.get('character')
                if char not in ('Adventurer','Tank','Ranger'): char='Adventurer'
                if kind=='create':
                    if len(rooms)>=64:
                        await send(ws,{'type':'error','message':'Relay full.'}); continue
                    code=''.join(secrets.choice(ALPHABET) for _ in range(6))
                    while code in rooms: code=''.join(secrets.choice(ALPHABET) for _ in range(6))
                    room={'host':ws,'guest':None,'started':False}; rooms[code]=room; role='host'
                    await send(ws,{'type':'created','code':code})
                else:
                    value=d.get('code'); code=value.strip().upper() if isinstance(value,str) else ''
                    candidate=rooms.get(code)
                    if not candidate or candidate['started'] or candidate['guest'] is not None or candidate['host'].closed:
                        await send(ws,{'type':'error','message':'Room not found, full, or already started.'}); continue
                    room=candidate; room['guest']=ws; role='guest'
                    await send(ws,{'type':'joined','code':code}); await send(room['host'],{'type':'peer','character':char})
                continue
            if role=='host':
                if kind=='start' and room['guest'] is not None and not room['started']:
                    room['started']=True; await send(room['guest'],{'type':'start'})
                elif room['started'] and kind in ('state','panel','panelClose'): await send(room['guest'],d)
            elif role=='guest' and room['started'] and kind in ('input','action','choice') and len(msg.data)<=2048:
                await send(room['host'],d)
    finally:
        clients.discard(ws)
        if room and rooms.get(code) is room:
            if role=='host' or room['started']:
                rooms.pop(code,None); other=room['guest'] if role=='host' else room['host']; await send(other,{'type':'left'})
            elif role=='guest':
                room['guest']=None; await send(room['host'],{'type':'left'})
    return ws
app=web.Application(client_max_size=512*1024)
app.router.add_get('/',index)
app.router.add_get('/index.html',index)
app.router.add_get('/health',health)
app.router.add_get('/coop',websocket)
if __name__=='__main__': web.run_app(app,host='0.0.0.0',port=int(os.environ.get('PORT','8080')))
