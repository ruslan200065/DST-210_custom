"""Live stdio round-trip against Studio with synthetic frames and simulated USB."""
import asyncio
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import zlib
os.environ['QT_QPA_PLATFORM']='offscreen'
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from studio import Studio, QApplication, Link, demo, QFontDatabase, protocols
from mcp_api import endpoint, TOOLS
from assistant_bridge import config

async def run(root):
    os.environ['RUSXRAY_RUNTIME']=root
    app=QApplication([])
    for font in ['segoeui','segoeuib','consola']:
        QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font+'.ttf')
    w=Studio()
    w.show()
    w.timer.stop()
    b=w.bridge
    def layout():
        for i in range(3):app.processEvents()
        assert b.button.isVisible() and not w.note.geometry().intersects(b.button.geometry())
        assert b.button.width()>=b.button.sizeHint().width()
    layout()
    assert not b.server.isListening()
    async def pump():
        while True:
            app.processEvents()
            await asyncio.sleep(.005)
    task=asyncio.create_task(pump())
    cmd=json.loads(config(False))['mcpServers']['rusxray']
    if len(sys.argv)>1:cmd=dict(command=str(Path(sys.argv[1]).resolve()),args=[])
    params=StdioServerParameters(**cmd,env=dict(os.environ))
    try:
        async with stdio_client(params) as (rd,wr), ClientSession(rd,wr) as s:
            await s.initialize()
            assert set(x.name for x in (await s.list_tools()).tools)==set(TOOLS)
            async def call(tool,fail=False,image=False,**args):
                r=await asyncio.wait_for(s.call_tool(tool,args),12)
                assert bool(r.isError)==fail,(tool,str(r.content)[:400])
                if fail:return
                if image:
                    assert r.content[1].type=='image'
                    assert base64.b64decode(r.content[1].data).startswith(b'\x89PNG')
                    if os.environ.get('MCP_SHOTS'):
                        Path(os.environ['MCP_SHOTS'],args.get('kind','screen')+'.png').write_bytes(base64.b64decode(r.content[1].data))
                return json.loads(r.content[0].text)
            await call('status',fail=True)
            w.demo_mode()
            for i in range(24):
                for m in demo(i):w.accept(time.time(),m)
            w.sync()
            b.open_panel()
            b.enable.setChecked(True)
            layout()
            assert endpoint().exists()
            assert (await call('status'))['source']=='demo'
            x=await call('read_scope')
            assert x['peak_hz']==1000 and not x['clipped']
            fid=x['frame_id']
            for i in range(25,150):w.accept(time.time(),next(demo(i)))
            for k in ['scope','fft']:
                assert (await call('graph',image=True,kind=k,frame_id=fid))['frame_id']==fid
            assert (await call('read_meter',samples=3))['samples']==3
            await call('graph',image=True,kind='meter')
            assert len((await call('recent_messages',kind='uart',limit=3))['messages'])==3
            if os.environ.get('MCP_SHOTS'):
                b.grab().save(str(Path(os.environ['MCP_SHOTS'],'mcp.png')))
            await call('set_mode',mode='scope',fail=True)
            await call('read_meter',samples=-5,fail=True)
            await call('graph',frame_id='unknown',fail=True)
            raw=protocols.example()
            w.accept(time.time(),dict(t='wave',src='demo',hz=6000000,perVolt=50,zero=128,cnt=len(raw),d=base64.b64encode(raw).decode()))
            assert '1726' in (await call('decode_frame',profile='can'))['report']
            w.end()
            assert not endpoint().exists()
            w.reset()
            w.link=Link('TEST')
            def msg(t,**kw):w.accept(time.time(),dict(t=t,**kw))
            msg('hello',proto=1,dev='DST-210',fw='RusXray 1.9b1',caps=['ctl18','rx17'])
            q=w.link.tx
            msg('ack',id=q.get_nowait()['id'],ok=True)
            assert q.get_nowait()['do']=='get'
            msg('state',app='menu')
            b.open_panel()
            b.enable.setChecked(True)
            await call('set_mode',mode='scope',fail=True)
            assert q.empty()
            b.control.setChecked(True)
            layout()
            await call('set_mode',mode='gen',fail=True)
            assert q.empty()
            async def start(tool,cmd,fail=False,image=False,**args):
                pending=asyncio.create_task(call(tool,fail=fail,image=image,**args))
                for i in range(300):
                    if not q.empty():break
                    if pending.done():await pending
                    await asyncio.sleep(.01)
                req=q.get_nowait()
                assert req['do']==cmd,req
                return pending,req
            pending,req=await start('set_mode','app',mode='scope')
            assert req['to']=='scope' and q.get_nowait()['do']=='get'
            msg('ack',id=req['id'],ok=True)
            msg('state',app='logger',view='scope')
            assert (await pending)['ack']
            ctl=dict(tb=6,r=6,dc=1,man=0,level=128,norm=0,fall=0,trail=1,a=75,b=225,cur=1,zero=2048,run='run')
            for tool,args in [('scope_settings',{}),('configure_scope',dict(time_us_div=200,range_index=7,threshold=144)),('scope_action',dict(action='stop'))]:
                pending,req=await start(tool,'ctl',**args)
                msg('ack',id=req['id']+99,ok=True)
                if tool=='configure_scope':
                    assert req['op']==5 and req['level']==144 and req['tb']==7 and req['r']==7
                    ctl.update({k:v for k,v in req.items() if k in ctl})
                msg('ctl',id=req['id'],**ctl)
                assert not pending.done()
                msg('ack',id=req['id'],ok=True)
                assert (await pending)['ack']
            await call('configure_scope',time_us_div=100,range_index=15,fail=True)
            assert q.empty()
            pending,req=await start('scope_action','ctl',action='single',fail=True)
            msg('ack',id=req['id'],ok=False)
            await pending
            pending,req=await start('device_screen','screen',image=True)
            msg('ack',id=req['id'],ok=True)
            for y in range(240):
                msg('screen',w=320,h=240,y=y,d=base64.b64encode(bytes([255,0,0,63,255,255])).decode())
            assert (await pending)['ack']
            pending,req=await start('fetch_stopped','bulk')
            msg('ack',id=req['id'],ok=True)
            msg('capture',cnt=len(raw),cap=4,hz=6000000,perVolt=50,zero=128)
            msg('capdata',cap=4,at=0,cnt=len(raw),d=base64.b64encode(raw).decode(),crc=zlib.crc32(raw))
            assert (await pending)['capture']=='full'
            msg('meter',pos=1,num=False,lcd='OL',unit='V')
            assert not (await call('read_meter'))['numeric']
            w.link=None
            w.end()
            await call('status',fail=True)
            assert not b.control.isChecked()
            print('PASS 12 MCP tools via stdio, scoped permissions, demo, frame IDs, graphs, CAN, USB ACK/readback, LCD, bulk, disconnect')
    finally:
        w.link=None
        w.close()
        task.cancel()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as root:
        asyncio.run(run(root))
