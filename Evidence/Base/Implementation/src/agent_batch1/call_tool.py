"""Fixed CLI wrapper. Unscoped calls are manual/unattributed, never Agent evidence."""
import argparse
import sys
from .tools import FrozenTools, TOOL_DEFINITIONS, _json
from .run_log import MANUAL, HOSTED, begin, record, finish, encode


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-id')
    p.add_argument('name')
    p.add_argument('arguments')
    a = p.parse_args()
    request = {'name': a.name, 'rawArguments': a.arguments}
    channel = HOSTED if a.run_id is not None else MANUAL
    run_id = a.run_id if channel == HOSTED else begin(MANUAL, encode(request)).name
    try:
        request['arguments'] = _json(a.arguments)
        if a.name == 'list_tools':
            if request['arguments'] != {}:
                raise ValueError('No arguments accepted')
            result = {'tools': TOOL_DEFINITIONS, 'runtimeIsolation':'NOT_COMPLETE_OTHER_HOST_TOOLS_EXIST'}
        else:
            result = FrozenTools().dispatch(a.name, request['arguments'])
        response, code = {'ok': True, 'result': result}, 0
    except Exception as exc:
        response, code = {'ok': False, 'code': getattr(exc,'code',type(exc).__name__)}, 1
    data = encode(response)
    record(run_id, channel, request, response, code)
    if channel == MANUAL:
        finish(run_id, MANUAL, data, code)
    print('runId=' + run_id, file=sys.stderr)
    sys.stdout.buffer.write(data)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
