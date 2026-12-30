"""Short-lived stdio adapter. Run ID comes from supervisor, never a tool argument."""
import argparse
import json
import sys
from .run_log import CLI, record
from .tools import FrozenTools, TOOL_DEFINITIONS, _json


def handle(req):
    method = req.get('method')
    ident = req.get('id')
    if ident is None:
        return None
    if method == 'initialize':
        result = {'protocolVersion': req['params']['protocolVersion'], 'capabilities': {'tools': {}},
                  'serverInfo': {'name':'hkrmb-frozen-readonly','version':'0.1.1'}}
    elif method == 'tools/list':
        result = {'tools': TOOL_DEFINITIONS}
    elif method == 'ping':
        result = {}
    elif method == 'tools/call':
        try:
            output = FrozenTools().dispatch(req['params']['name'], req['params'].get('arguments', {}))
            result = {'content':[{'type':'text','text':json.dumps(output)}],'isError':False}
        except Exception as exc:
            error = {'status':'REJECTED','code':getattr(exc,'code',type(exc).__name__)}
            result = {'content':[{'type':'text','text':json.dumps(error)}],'isError':True}
    else:
        return {'jsonrpc':'2.0','id':ident,'error':{'code':-32601,'message':'Method not allowed'}}
    return {'jsonrpc':'2.0','id':ident,'result':result}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    for line in sys.stdin:
        req = line
        try:
            req = _json(line)
            response = handle(req)
            if response is None:
                continue
        except (ValueError, KeyError, TypeError, AttributeError):
            response = {'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Invalid message'}}
        failed = 'error' in response or response.get('result', {}).get('isError', False)
        record(args.run_id, CLI, req, response, int(failed))
        print(json.dumps(response), flush=True)


if __name__ == '__main__':
    main()
