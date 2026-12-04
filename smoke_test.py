"""Check protocol and live reading without printing mail or credentials."""
import json
import os
import subprocess
import sys

process = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), 'server.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def call(method, params=None):
    process.stdin.write(json.dumps({'jsonrpc':'2.0', 'id':1, 'method':method, 'params':params or {}})+'\n')
    process.stdin.flush()
    result = json.loads(process.stdout.readline())
    assert 'result' in result, result
    return result['result']

try:
    call('initialize', {'protocolVersion':'2025-11-25', 'capabilities':{}, 'clientInfo':{'name':'smoke-test','version':'1'}})
    tools = call('tools/list')['tools']
    assert {t['name'] for t in tools} == {'latest_emails','read_email','list_attachments','download_attachment'}
    assert all(t['annotations']['readOnlyHint'] for t in tools if t['name'] != 'download_attachment')
    assert not next(t for t in tools if t['name'] == 'download_attachment')['annotations']['readOnlyHint']
    assert call('tools/call', {'name':'read_email','arguments':{'uid':'1:*'}})['isError']
    assert call('tools/call', {'name':'latest_emails','arguments':{'limit':'bad'}})['isError']
    print('MCP handshake, schemas, read-only annotations, validation: PASS', flush=True)
    listed = call('tools/call', {'name':'latest_emails','arguments':{'limit':1}})
    if listed['isError']:
        raise RuntimeError(listed['content'][0]['text'])
    rows = json.loads(listed['content'][0]['text'])
    print('Live INBOX listing: PASS (content not displayed)', flush=True)
    if rows:
        result = call('tools/call', {'name':'read_email','arguments':{'uid':rows[0]['uid']}})
        if result['isError']:
            raise RuntimeError(result['content'][0]['text'])
        print('Live message reading: PASS (content not displayed)', flush=True)
    else:
        print('INBOX empty; message reading not exercised', flush=True)
finally:
    process.stdin.close()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
