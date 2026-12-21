"""Loopback-only JetStream delivery and idempotent result experiment."""
import asyncio, json, secrets, socket, sqlite3, subprocess, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'deps'))
import nats
from nats.js.api import ConsumerConfig, AckPolicy, StorageType

def choose(windows, mac, ac, paused):
    if paused is not False:return None
    if windows is True:return 'windows'
    if mac is True and ac is True:return 'mac'
    return None

async def run(folder):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    token=secrets.token_hex(24)
    conf=folder/'lab.conf'
    conf.write_text(f'listen: "127.0.0.1:{port}"\nauthorization {{ token: "{token}" }}\njetstream {{ store_dir: "{folder.as_posix()}/data", max_file_store: 32MB, max_memory_store: 8MB }}\n')
    proc=subprocess.Popen([str(HERE/'nats-server.exe'),'-c',str(conf)],cwd=folder,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    db=sqlite3.connect(folder/'results.db')
    db.execute('create table results(id integer primary key, value integer)')
    nc=None
    try:
        for i in range(100):
            if proc.poll() is not None:raise RuntimeError('lab server exited')
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=.15):break
            except OSError:await asyncio.sleep(.05)
        async def connect():
            return await nats.connect(f'nats://127.0.0.1:{port}',token=token,allow_reconnect=False)
        nc=await connect()
        js=nc.jetstream()
        await js.add_stream(name='LAB',subjects=['lab.jobs'],storage=StorageType.FILE)
        for i in range(12):
            await js.publish('lab.jobs',str(i).encode(),headers={'Nats-Msg-Id':str(i)})
        duplicate=await js.publish('lab.jobs',b'0',headers={'Nats-Msg-Id':'0'})
        assert duplicate.duplicate
        sub=await js.pull_subscribe('lab.jobs',durable='worker',config=ConsumerConfig(
            durable_name='worker',ack_policy=AckPolicy.EXPLICIT,ack_wait=1,max_deliver=3))
        def commit(msg):
            key=int(msg.data)
            with db:
                db.execute('insert or ignore into results values (?,?)',(key,key*key))
        first=(await sub.fetch(1,timeout=3))[0]
        commit(first)
        await nc.close()
        await asyncio.sleep(1.2)
        nc=await connect()
        js=nc.jetstream()
        sub=await js.pull_subscribe('lab.jobs',durable='worker')
        replay=0
        for _ in range(12):
            msg=(await sub.fetch(1,timeout=3))[0]
            if msg.metadata.num_delivered>1:
                assert msg.data==first.data
                replay+=1
            commit(msg)
            await msg.ack_sync()
        info=await sub.consumer_info()
        assert replay==1 and info.num_pending==info.num_ack_pending==0
        assert db.execute('select * from results order by id').fetchall()==[(i,i*i) for i in range(12)]
        print(json.dumps(dict(jobs=12,deliveries=13,redeliveries=replay,unique_results=12,pending=0,duplicate_publish_blocked=True)))
    finally:
        if nc and not nc.is_closed:await nc.close()
        db.close()
        proc.terminate()
        proc.wait(timeout=5)

if __name__=='__main__':
    assert choose(True,True,True,False)=='windows'
    assert choose(False,True,True,False)=='mac'
    assert choose(False,True,False,False) is None
    assert choose(True,True,True,True) is None
    assert choose(False,True,None,False) is None
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        asyncio.run(asyncio.wait_for(run(Path(d)),30))
