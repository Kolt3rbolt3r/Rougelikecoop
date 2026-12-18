"""V0.070-dev1 private browser lobby relay; run with python server.py."""
import asyncio, json, os, secrets, time
from collections import deque
from pathlib import Path
from aiohttp import web, WSMsgType
ROOT=Path(__file__).resolve().parent
VERSION='0.070-dev1'
ALPHABET='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
GRACE=60
rooms={}
clients={}
async def index(request):
    return web.FileResponse(ROOT/'index.html',headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})
async def health(request):
    return web.json_response({'ok':True,'version':VERSION})
def encode(d): return json.dumps(d,separators=(',',':'))
class Peer:
    def __init__(self,ws):
        self.ws=ws; self.queue=deque(); self.wake=asyncio.Event(); self.task=asyncio.create_task(self.writer())
    def put(self,kind,raw):
        if self.ws.closed: return
        # Only complete snapshots and continuous inputs are replaceable. Commands preserve order.
        if kind in ('state','input') and self.queue and self.queue[-1][0]==kind:
            self.queue[-1]=(kind,raw)
        elif len(self.queue)>=64:
            asyncio.create_task(self.ws.close(code=1013,message=b'Connection slow; reconnect'))
        else: self.queue.append((kind,raw))
        self.wake.set()
    async def writer(self):
        try:
            while not self.ws.closed:
                await self.wake.wait(); self.wake.clear()
                while self.queue:
                    _,raw=self.queue.popleft()
                    await asyncio.wait_for(self.ws.send_str(raw),8)
        except (ConnectionError,RuntimeError,asyncio.TimeoutError):
            await self.ws.close(code=1013,message=b'Connection interrupted')
def send(ws,data):
    p=clients.get(ws)
    if p: p.put(data['type'],encode(data))
def forward(ws,kind,raw):
    p=clients.get(ws)
    if p: p.put(kind,raw)
def other_role(role):return 'guest' if role=='host' else 'host'
def end_room(code,room,reason='Partner left the session.'):
    if rooms.get(code) is not room:return
    rooms.pop(code,None)
    for role in ('host','guest'):
        handle=room['expiry'].pop(role,None)
        if handle:handle.cancel()
        send(room.get(role),{'type':'left','message':reason})
def expire(code,room,role):
    if rooms.get(code) is room and room.get(role) is None:
        end_room(code,room,'Reconnect window expired.')
async def websocket(request):
    if len(clients)>=160: raise web.HTTPServiceUnavailable(text='Relay full')
    origin=request.headers.get('Origin')
    if origin not in (None,'null',f'https://{request.host}',f'http://{request.host}'):
        raise web.HTTPForbidden(text='Open the hosted game URL')
    ws=web.WebSocketResponse(heartbeat=30,max_msg_size=512*1024,compress=True)
    await ws.prepare(request); peer=Peer(ws); clients[ws]=peer
    room=code=role=None
    rate_start=time.monotonic(); count=0
    try:
        async for msg in ws:
            if msg.type!=WSMsgType.TEXT: continue
            now=time.monotonic()
            if now-rate_start>=1: rate_start,count=now,0
            count+=1
            if count>180:
                await ws.close(code=1008,message=b'Rate limit'); break
            try:
                d=json.loads(msg.data)
                if not isinstance(d,dict):continue
            except ValueError:continue
            kind=d.get('type')
            if kind=='ping':send(ws,{'type':'pong','id':d.get('id')});continue
            if not room:
                if kind not in ('create','join','resume') or d.get('version')!=VERSION:
                    send(ws,{'type':'error','message':'Refresh both browsers to V0.062.'});continue
                char=d.get('character')
                if char not in ('Adventurer','Tank','Ranger','Arcanist'):char='Adventurer'
                starter=d.get('starter') is True and char in ('Adventurer','Tank')
                value=d.get('code'); code=value.strip().upper() if isinstance(value,str) else ''
                if kind=='create':
                    if len(rooms)>=64:send(ws,{'type':'error','message':'Relay full.'});continue
                    code=''.join(secrets.choice(ALPHABET) for _ in range(6))
                    while code in rooms:code=''.join(secrets.choice(ALPHABET) for _ in range(6))
                    role='host'; token=secrets.token_urlsafe(24)
                    room={'host':ws,'guest':None,'started':False,'tokens':{'host':token},'characters':{'host':char},'starters':{'host':starter},'expiry':{}};rooms[code]=room
                    send(ws,{'type':'created','code':code,'token':token})
                elif kind=='join':
                    candidate=rooms.get(code)
                    if not candidate or candidate['started'] or candidate['guest'] is not None or candidate['host'] is None or candidate['host'].closed:
                        send(ws,{'type':'error','message':'Room not found, full, or already started.'});continue
                    room=candidate; role='guest'; token=secrets.token_urlsafe(24);room['guest']=ws;room['tokens'][role]=token;room['characters'][role]=char;room['starters'][role]=starter
                    send(ws,{'type':'joined','code':code,'token':token});send(room['host'],{'type':'peer','character':char,**({'starter':True} if starter else {})})
                else:
                    candidate=rooms.get(code); r=d.get('role'); token=d.get('token')
                    if not candidate or r not in ('host','guest') or not isinstance(token,str) or not secrets.compare_digest(candidate['tokens'].get(r,'!'),token):
                        send(ws,{'type':'error','message':'Session expired or invalid reconnect token.'});continue
                    room=candidate;role=r;old=room.get(role);room[role]=ws
                    handle=room['expiry'].pop(role,None)
                    if handle:handle.cancel()
                    if old and old is not ws:asyncio.create_task(old.close(code=1000,message=b'Replaced by reconnect'))
                    other=room.get(other_role(role));connected=other is not None and not other.closed
                    send(ws,{'type':'resumed','code':code,'peer':connected,'started':room['started'],'character':room['characters'].get(other_role(role),'Adventurer'), 'starter':room['starters'].get(other_role(role),False)})
                    if connected:send(other,{'type':'peerBack','character':room['characters'].get(role,'Adventurer'), 'starter':room['starters'].get(role,False)})
                continue
            if rooms.get(code) is not room or room.get(role) is not ws:break
            other=room.get(other_role(role))
            if kind=='leave':end_room(code,room);break
            if role=='host':
                if kind=='start' and other is not None and not room['started']:
                    room['started']=True;send(other,{'type':'start'})
                elif room['started'] and kind in ('state','layout','panel','panelClose'):forward(other,kind,msg.data)
            elif role=='guest' and room['started'] and kind in ('input','action','choice','pause') and len(msg.data)<=2048:
                forward(other,kind,msg.data)
    finally:
        clients.pop(ws,None);peer.task.cancel()
        if room and rooms.get(code) is room and room.get(role) is ws:
            room[role]=None
            if role=='guest' and not room['started']:
                room['tokens'].pop(role,None);send(room['host'],{'type':'peerLeftLobby'})
            else:
                send(room.get(other_role(role)),{'type':'peerLost','seconds':GRACE})
                room['expiry'][role]=asyncio.get_running_loop().call_later(GRACE,expire,code,room,role)
    return ws
app=web.Application(client_max_size=512*1024)
app.router.add_get('/',index);app.router.add_get('/index.html',index);app.router.add_get('/health',health);app.router.add_get('/coop',websocket)
if __name__=='__main__':web.run_app(app,host='0.0.0.0',port=int(os.environ.get('PORT','8080')))
