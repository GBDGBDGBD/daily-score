import os, shutil, platform, json, socket, ssl
from pathlib import Path
def read(p):
    return Path(p).read_text().strip() if Path(p).is_file() else None
def tls(host):
    try:
        with socket.create_connection((host,443),3) as con:
            with ssl.create_default_context().wrap_socket(con,server_hostname=host) as s:
                return s.version()
    except OSError as e:
        return type(e).__name__
print(json.dumps(dict(os=platform.system(), arch=platform.machine(), cores=os.cpu_count(),
    quota=read('/sys/fs/cgroup/cpu.max'), memory_limit=read('/sys/fs/cgroup/memory.max'),
    free_bytes=shutil.disk_usage('.').free,root=os.geteuid()==0,display=bool(os.getenv('DISPLAY')),
    cuda_device=Path('/dev/nvidia0').exists(), writable=os.access('cloud3d/runs',os.W_OK),
    github_run=os.getenv('GITHUB_RUN_ID'), revision=os.getenv('GITHUB_SHA'),
    tls={h:tls(h) for h in ('github.com','download.blender.org','pypi.org','projects.blender.org')}),indent=2))
