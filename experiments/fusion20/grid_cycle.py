"""Loopback-only JetStream delivery and idempotent result experiment."""
import time, random, os, msvcrt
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
    peer=None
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
        size=random.Random(slot).randint(8,24)
        for i in range(size):
            await js.publish('lab.jobs',str(i).encode(),headers={'Nats-Msg-Id':str(i)})
        duplicate=await js.publish('lab.jobs',b'0',headers={'Nats-Msg-Id':'0'})
        assert duplicate.duplicate
        sub=await js.pull_subscribe('lab.jobs',durable='worker',config=ConsumerConfig(
            durable_name='worker',ack_policy=AckPolicy.EXPLICIT,ack_wait=1,max_deliver=3))
        peer=await connect()
        other=await peer.jetstream().pull_subscribe('lab.jobs',durable='worker')
        a,b=await asyncio.gather(sub.fetch(1,timeout=3),other.fetch(1,timeout=3))
        stale=a[0]
        def commit(msg):
            key=int(msg.data)
            with db:
                return db.execute('insert or ignore into results values (?,?)',(key,key*key)).rowcount
        assert commit(b[0])==1
        await b[0].ack_sync()
        await nc.close()
        await asyncio.sleep(1.25)
        replay=0
        for _ in range(size-1):
            msg=(await other.fetch(1,timeout=3))[0]
            if msg.metadata.num_delivered>1:
                assert msg.data==stale.data
                replay+=1
            assert commit(msg)==1
            await msg.ack_sync()
        assert commit(stale)==0
        info=await other.consumer_info()
        assert replay==1 and info.num_pending==info.num_ack_pending==0
        assert db.execute('select * from results order by id').fetchall()==[(i,i*i) for i in range(size)]
        return dict(status='pass',jobs=size,clients=2,recovered=replay,late_duplicate_rejected=1,pending=0)
    finally:
        if peer:await peer.close()
        if nc and not nc.is_closed:await nc.close()
        db.close()
        proc.terminate()
        proc.wait(timeout=5)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    slot=int(time.time()//300)
    root=HERE.parents[1]
    with (HERE/'cycle.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        out=HERE/f'cycle-{slot}.json'
        if out.exists():sys.exit(0)
        if any((p/'PAUSE').exists() for p in (root,HERE,root/'olie-technical-v21',root/'olie-specialist-c68k-arm64-v1')) or (root/'xld/oracle_inference_active.json').exists():
            sys.exit(0)
        sys.path.insert(0,str(root/'olie53'))
        import worker
        worker.guard()
        try:
            with tempfile.TemporaryDirectory(dir=HERE) as d:
                result=asyncio.run(asyncio.wait_for(run(Path(d)),30))
        except Exception as e:
            result=dict(status='failed',error=type(e).__name__)
        result.update(slot=slot)
        tmp=out.with_suffix('.tmp')
        tmp.write_text(json.dumps(result))
        os.replace(tmp,out)
        for f in HERE.glob('cycle-*.json'):
            if f.stem[6:].isdigit() and int(f.stem[6:])<slot-2016:f.unlink()
        print(result)
        sys.exit(int(result['status']!='pass'))
