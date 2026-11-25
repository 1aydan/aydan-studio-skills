"""Tripo3D / Meshy client (Python 3 stdlib only) - create a task, wait for it, download every output.

    python gen3d.py balance --service tripo
    python gen3d.py text  --service meshy --prompt "stylized wooden barrel" --out gen/barrel
    python gen3d.py image --service tripo --image front.png --image left.png --out gen/knight --yes
    python gen3d.py task  --service tripo --endpoint models/convert --json '{"input": "<id>", "format": "FBX"}' --out gen/x --yes
    python gen3d.py wait  --service meshy --task <id> --kind openapi/v1/image-to-3d --out gen/knight

Without --yes nothing is spent: the request and a credit estimate are printed instead.
Keys: env TRIPO_API_KEY / MESHY_API_KEY, else <skill>/local.json {"tripo_api_key", "meshy_api_key"}.
"""
import argparse, base64, json, mimetypes, os, sys, time, uuid
import urllib.error, urllib.parse, urllib.request

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICES = {
    'tripo': dict(base='https://openapi.tripo3d.ai/v3', env='TRIPO_API_KEY', key='tripo_api_key', poll=2,
                  model='v3.1-20260211', done={'success'}, fail={'failed', 'cancelled', 'banned', 'expired'}),
    'meshy': dict(base='https://api.meshy.ai', env='MESHY_API_KEY', key='meshy_api_key', poll=5,
                  model='latest', done={'SUCCEEDED'}, fail={'FAILED', 'CANCELED'}),
}
VIEWS = ['front', 'left', 'back', 'right']
FORMATS = {'glb', 'fbx', 'obj', 'mtl', 'usdz', 'stl', '3mf', 'blend', 'pre_remeshed_glb'}


def log(*a):
    print(*a, flush=True)


def endpoint(path):
    """'models/convert' or '/models/convert' -> '/models/convert' (no leading slash avoids Git Bash path mangling)."""
    return '/' + path.strip().lstrip('/')


def api_key(service):
    s = SERVICES[service]
    key = os.environ.get(s['env'])
    path = os.path.join(SKILL, 'local.json')
    if not key and os.path.exists(path):
        key = json.load(open(path, encoding='utf-8')).get(s['key'])
    return key


# ---------------------------------------------------------------- HTTP
def http(method, url, key=None, body=None, data=None, ctype=None, tries=6):
    """JSON request with retries on 429 / 5xx / network errors (honours Retry-After). Returns parsed JSON."""
    headers = {'Accept': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    if body is not None:
        data, ctype = json.dumps(body).encode(), 'application/json'
    if ctype:
        headers['Content-Type'] = ctype
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, headers, method=method), timeout=120) as r:
                return json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            text = e.read().decode('utf-8', 'replace')[:800]
            if (e.code == 429 or e.code >= 500) and i < tries - 1:
                wait = float(e.headers.get('Retry-After') or min(32, 2 ** (i + 1)))
                log(f'  HTTP {e.code}, retry in {wait:.0f}s')
                time.sleep(wait)
                continue
            sys.exit(f'HTTP {e.code} {method} {url}\n{text}')
        except urllib.error.URLError as e:
            if i < tries - 1:
                time.sleep(min(32, 2 ** (i + 1)))
                continue
            sys.exit(f'network error {method} {url}: {e.reason}')


def download(url, path):
    with urllib.request.urlopen(url, timeout=600) as r, open(path, 'wb') as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return path


# ---------------------------------------------------------------- service adapters
def create(service, key, endpoint, body):
    r = http('POST', SERVICES[service]['base'] + endpoint, key, body)
    if service == 'tripo':
        if r.get('code') != 0:
            sys.exit(f'Tripo error: {r}')
        return r['data']['task_id']
    return r['result']


def get(service, key, task_id, kind=None):
    if service == 'tripo':
        return http('GET', f"{SERVICES['tripo']['base']}/tasks/{task_id}", key)['data']
    return http('GET', f"{SERVICES['meshy']['base']}{kind}/{task_id}", key)


def wait(service, key, task_id, kind=None, timeout=2400):
    s, t0, last = SERVICES[service], time.time(), None
    while True:
        task = get(service, key, task_id, kind)
        status, progress = task.get('status'), task.get('progress')
        if (status, progress) != last:
            log(f'  {task_id}: {status} {progress if progress is not None else ""}')
            last = (status, progress)
        if status in s['done']:
            return task
        if status in s['fail']:
            err = task.get('error_message') or task.get('task_error') or task.get('error_code')
            sys.exit(f'task {task_id} {status}: {err}')
        if time.time() - t0 > timeout:
            sys.exit(f'timed out after {timeout}s - resume later with: gen3d.py wait --task {task_id}')
        time.sleep(s['poll'])


def outputs(service, task):
    """[(key path, url)] of every downloadable output in a finished task."""
    if service == 'tripo':
        roots = {'output': task.get('output') or {}}
    else:
        roots = {k: task[k] for k in ('model_urls', 'texture_urls', 'thumbnail_url', 'result') if task.get(k)}
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, path + [k])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, path + [str(i)])
        elif isinstance(node, str) and node.startswith('http'):
            found.append((path, node))
    walk(roots, [])
    return found


def save_outputs(service, task, out, name):
    files = []
    for path, url in outputs(service, task):
        ext = os.path.splitext(urllib.parse.urlparse(url).path)[1] or '.bin'
        if path[0] == 'model_urls' and path[-1] in FORMATS:
            fname = f'{name}{"_pre_remesh" if path[-1].startswith("pre") else ""}{ext}'
        else:
            label = '_'.join(p.removesuffix('_url') for p in path
                             if not p.isdigit() and p not in ('output', 'result', 'texture_urls'))
            fname = f'{name}{ext}' if label == 'model' else f'{name}_{label}{ext}'
        files.append(download(url, os.path.join(out, fname)))
        log(f'  saved {files[-1]}')
    return files


def tripo_upload(key, path):
    boundary = uuid.uuid4().hex
    mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
    data = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{os.path.basename(path)}"\r\n'
            f'Content-Type: {mime}\r\n\r\n').encode() + open(path, 'rb').read() + f'\r\n--{boundary}--\r\n'.encode()
    r = http('POST', SERVICES['tripo']['base'] + '/files', key, data=data,
             ctype=f'multipart/form-data; boundary={boundary}')
    return r['data']['file_token']


def image_ref(service, key, src, dry):
    """Local file -> Tripo file_token / Meshy data URI; URLs pass through."""
    if src.startswith('http'):
        return src
    if not os.path.exists(src):
        sys.exit(f'image not found: {src}')
    if dry:
        return f'<{src}>'
    if service == 'tripo':
        return tripo_upload(key, src)
    mime = mimetypes.guess_type(src)[0] or 'image/png'
    return f'data:{mime};base64,' + base64.b64encode(open(src, 'rb').read()).decode()


# ---------------------------------------------------------------- requests per command
def build_steps(a, key, dry):
    """[(endpoint, body)] - a step body may hold '$prev' = previous task id (Meshy refine)."""
    texture, svc = not a.no_texture, a.service
    model = a.model or SERVICES[svc]['model']
    if svc == 'tripo':
        common = dict(model=model, texture=texture, pbr=texture and a.pbr, quad=a.quad)
        if a.faces:
            common['face_limit'] = a.faces
        if a.cmd == 'text':
            prompt = a.prompt + (f', {a.pose.upper()}-pose' if a.pose else '')
            return [('/generation/text-to-model', dict(prompt=prompt, **common))]
        refs = [image_ref(svc, key, i, dry) for i in a.image]
        if len(refs) == 1:
            return [('/generation/image-to-model', dict(input=refs[0], **common))]
        return [('/generation/multiview-to-model', dict(inputs=[{v: r} for v, r in zip(VIEWS, refs)], **common))]

    mesh = dict(ai_model=model, target_formats=['glb', 'fbx'])
    if a.quad or a.faces:
        mesh.update(should_remesh=True, topology='quad' if a.quad else 'triangle')
        if a.faces:
            mesh['target_polycount'] = a.faces
    if a.pose:
        mesh['pose_mode'] = f'{a.pose}-pose'
    if a.cmd == 'text':
        steps = [('/openapi/v2/text-to-3d', dict(mode='preview', prompt=a.prompt, **mesh))]
        if texture:
            steps.append(('/openapi/v2/text-to-3d', dict(mode='refine', preview_task_id='$prev', enable_pbr=a.pbr,
                                                         target_formats=['glb', 'fbx'])))
        return steps
    tex = dict(should_texture=texture, enable_pbr=texture and a.pbr)
    refs = [image_ref(svc, key, i, dry) for i in a.image]
    if len(refs) == 1:
        return [('/openapi/v1/image-to-3d', dict(image_url=refs[0], **mesh, **tex))]
    return [('/openapi/v1/multi-image-to-3d', dict(image_urls=refs[:4], **mesh, **tex))]


def estimate(a):
    textured = not getattr(a, 'no_texture', True)
    if a.cmd == 'task':
        return 'see reference/services.md (raw task)'
    if a.service == 'tripo':
        base = (20 if textured else 10) if a.cmd == 'text' else (30 if textured else 20)
        return f'~{base + (5 if a.quad else 0)} credits (1 credit = $0.01)'
    if a.cmd == 'text':
        return f'~{20 + (10 if textured else 0)} credits (preview 20{" + refine 10" if textured else ""})'
    return f'~{30 if textured else 20} credits'


# ---------------------------------------------------------------- commands
def run(a):
    key = api_key(a.service)
    s = SERVICES[a.service]
    if a.cmd == 'balance':
        if not key:
            sys.exit(f'no key: set {s["env"]} or "{s["key"]}" in {os.path.join(SKILL, "local.json")}')
        r = http('GET', s['base'] + ('/account/balance' if a.service == 'tripo' else '/openapi/v1/balance'), key)
        log(json.dumps(r.get('data', r), indent=2))
        return

    dry = a.cmd != 'wait' and not a.yes
    if not key and not dry:
        sys.exit(f'no key: set {s["env"]} or "{s["key"]}" in {os.path.join(SKILL, "local.json")}')
    name = a.name or os.path.basename(os.path.normpath(a.out))
    os.makedirs(a.out, exist_ok=True)
    job_path = os.path.join(a.out, f'{name}_job.json')

    if a.cmd == 'wait':
        task = wait(a.service, key, a.task, a.kind and endpoint(a.kind), a.timeout)
        files = save_outputs(a.service, task, a.out, name)
        json.dump(dict(service=a.service, task_id=a.task, kind=a.kind, status=task.get('status'), files=files,
                       credits=task.get('credits_consumed', task.get('consumed_credits'))),
                  open(job_path, 'w'), indent=2)
        return

    steps = [(endpoint(a.endpoint), json.loads(a.json))] if a.cmd == 'task' else build_steps(a, key, dry)
    if dry:
        log(f'DRY RUN - {a.service}, nothing spent')
        for ep, body in steps:
            log(f'  POST {s["base"]}{ep}\n  {json.dumps(body)}')
        log(f'  estimate: {estimate(a)}')
        if key:
            r = http('GET', s['base'] + ('/account/balance' if a.service == 'tripo' else '/openapi/v1/balance'), key)
            log(f'  balance: {json.dumps(r.get("data", r))}')
        log('Re-run with --yes to create the task.')
        return

    job = dict(service=a.service, name=name, steps=[], files=[])
    prev, task = None, None
    for ep, body in steps:
        body = {k: (prev if v == '$prev' else v) for k, v in body.items()}
        tid = create(a.service, key, ep, body)
        shown = {k: (v[:40] + '...' if isinstance(v, str) and v.startswith('data:') else v) for k, v in body.items()}
        job['steps'].append(dict(endpoint=ep, task_id=tid, request=shown))
        json.dump(job, open(job_path, 'w'), indent=2)
        log(f'created {tid} ({ep})')
        task = wait(a.service, key, tid, ep, a.timeout)
        job['steps'][-1]['credits'] = task.get('credits_consumed', task.get('consumed_credits'))
        prev = tid
    job['status'] = task.get('status')
    job['files'] = save_outputs(a.service, task, a.out, name)
    json.dump(job, open(job_path, 'w'), indent=2)
    log(f'done: {len(job["files"])} files, job -> {job_path}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)

    def cmd(n, **kw):
        c = sub.add_parser(n, **kw)
        c.add_argument('--service', choices=SERVICES, required=True)
        return c
    cmd('balance', help='show credits (free)')
    for n in ('text', 'image'):
        c = cmd(n, help=f'{n} -> 3D model')
        if n == 'text':
            c.add_argument('--prompt', required=True)
        else:
            c.add_argument('--image', action='append', required=True, help='file or URL; repeat for multi-view '
                           '(front, left, back, right)')
        c.add_argument('--no-texture', action='store_true', help='mesh only (cheaper)')
        c.add_argument('--pbr', action='store_true', help='PBR maps (metal/rough/normal)')
        c.add_argument('--quad', action='store_true', help='quad remesh')
        c.add_argument('--faces', type=int, help='face / polycount target')
        c.add_argument('--model', help='service model version (default: recommended)')
        c.add_argument('--pose', choices=['a', 't'], help='character pose')
    t = cmd('task', help='any task endpoint with a raw JSON body')
    t.add_argument('--endpoint', required=True, help='e.g. animations/rig (tripo) or openapi/v1/remesh (meshy)')
    t.add_argument('--json', required=True)
    w = cmd('wait', help='wait for / re-download an existing task')
    w.add_argument('--task', required=True)
    w.add_argument('--kind', help='meshy only: the create endpoint, e.g. openapi/v1/image-to-3d')
    for c in sub.choices.values():
        if c.prog.split()[-1] != 'balance':
            c.add_argument('--out', required=True, help='output folder')
            c.add_argument('--name', help='file name stem (default: folder name)')
            c.add_argument('--timeout', type=int, default=2400)
            c.add_argument('--yes', action='store_true', help='actually create the task (spends credits)')
    a = p.parse_args()
    if a.cmd == 'wait' and a.service == 'meshy' and not a.kind:
        p.error('meshy wait needs --kind')
    run(a)


if __name__ == '__main__':
    main()
