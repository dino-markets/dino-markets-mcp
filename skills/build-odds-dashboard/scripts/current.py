"""Plan one Dino REST read. No network or credential lookup without --confirm-live."""
import argparse
import http.client
import json
import os
from pathlib import Path
import re
import runpy
import ssl
from urllib.parse import urlencode

MARKETS = {'nba': 'moneyline', 'epl': 'moneyline_3way'}
HOST = 'api.dino.markets'
KEY = re.compile(r'dino_(?:live|test)_[0-9a-f]{12}_[\w-]{43}',re.ASCII)
MAX = 4 * 1024 * 1024
COVERAGE_NOTE = "Dino flagged coverage for this request. Prices may be incomplete or come from a fallback feed."

def valid_event(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{32}', value) and not value.startswith('0'*28)

def plan(league, books=None, event=None):
    params = dict(league=league, markets=MARKETS[league], limit=1)
    if books is not None:
        keys = books.split(',')
        if (len(keys) > (2 if league == 'nba' else 20) or len(set(keys)) != len(keys)
                or any(not re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}', x) or x.startswith(('demo_', 'dino_')) for x in keys)):
            raise ValueError('Supply distinct real book keys, up to two for NBA. Omit --books for automatic selection.')
        params['books'] = books
    if event is not None:
        if not valid_event(event):
            raise ValueError('Use a 32-character lowercase hex Dino event ID or omit --event for one available match.')
        params['event_ids'] = event
    return '/v2/odds?' + urlencode(params, safe=',')

class UnexpectedCharge(ValueError):
    """Stop a recurring run if the API does not confirm the planned charge."""


def read_once(path, token, *, max_charge=1):
    connection = http.client.HTTPSConnection(HOST,timeout=15,context=ssl.create_default_context())
    try:
        connection.request('GET',path,headers={'Authorization':'Bearer '+token,'Accept':'application/json','X-Client':'dino-skills'})
        res=connection.getresponse()
        if res.status != 200:
            raise ValueError('Dino returned HTTP %d. Check access and usage before another request.' % res.status)
        body=res.read(MAX+1)
        if len(body)>MAX:
            raise ValueError('Oversized response. Select fewer books.')
        if max_charge is not None:
            last = res.getheader("X-Requests-Last", "")
            if not re.fullmatch("[0-9]{1,9}", last) or int(last) > max_charge:
                raise UnexpectedCharge("Missing or unexpected credit charge. Check usage before continuing.")
            print(f"API reported {int(last)} credit(s) used for this request.", flush=True)
        data = json.loads(body)
        # Never copy arbitrary response headers into an agent prompt or export.
        if isinstance(data, dict) and res.getheader('X-Dino-Hint', '').strip():
            data['note'] = COVERAGE_NOTE
        return data
    finally:
        connection.close()

def validate(data,league,books,event,token):
    if not isinstance(data,dict) or data.get('sample') or token in json.dumps(data):
        raise ValueError('Unexpected response. Nothing saved.')
    games=data.get('events')
    if games==[]:
        raise ValueError('No matching game. No more requests sent.')
    if not isinstance(games,list) or len(games)!=1 or not isinstance(games[0],dict):
        raise ValueError('Expected one game with book rows.')
    game=games[0]
    if game.get('league')!=league or not valid_event(game.get('id')) or (event and event!=game['id']):
        raise ValueError('Unexpected league or event.')
    rows=game.get('books')
    if not isinstance(rows,list) or not rows:
        raise ValueError('No book rows. A summary is insufficient.')
    keys = [b.get('key') for b in rows if isinstance(b, dict)]
    if (len(keys) != len(rows) or not all(isinstance(k, str) and k.strip() for k in keys)
            or len(set(keys)) != len(rows)):
        raise ValueError('Missing or duplicate book key.')
    if books and any(k not in books.split(',') for k in keys):
        raise ValueError('Unrequested book returned.')
    if not any(isinstance(m, dict) and m.get('key') == MARKETS[league] and m.get('period') == 'game'
               and m.get('main') is True and m.get('line', 1) is None and not m.get('player') and not m.get('team')
               for b in rows for m in b.get('markets', []) or []):
        raise ValueError('No full-game market in the response.')
    # Verify the same fixture, participant and timestamp contract used by the renderer.
    # Use the bundled module even if invoked by a host with a different import path.
    snapshot = runpy.run_path(str(Path(__file__).resolve().with_name('snapshot.py')))
    try:
        source = snapshot['select'](data, league, event, books)
        snapshot['require_current'](source, game, snapshot['book_rows'](game, source))
    except (ValueError, TypeError, OverflowError):
        raise ValueError('Incompatible odds snapshot. Nothing saved.') from None
    saved = {k:data[k] for k in ['as_of','events','next_cursor','partial'] if k in data}
    if data.get('note') == COVERAGE_NOTE:
        saved['note'] = COVERAGE_NOTE
    return saved

def main(argv=None,send=read_once):
    p=argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--league',required=True,choices=MARKETS)
    p.add_argument('--event')
    p.add_argument('--books')
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--confirm-live',action='store_true',help='One authenticated request, up to one Dino credit. No retries.')
    a=p.parse_args(argv)
    try:
        path=plan(a.league,a.books,a.event)
        if a.output.suffix.lower()!='.json' or not a.output.parent.is_dir() or a.output.exists() or a.output.is_symlink():
            raise ValueError('Select a new .json file in an existing directory.')
        print('GET https://'+HOST+path+'\nAt most one priced game, up to one credit.')
        if not a.confirm_live:
            print('Preview only. No request sent. Use --confirm-live only with approval and a privately configured DINO_API_KEY.')
            return
        token=os.environ.get('DINO_API_KEY','')
        if not KEY.fullmatch(token):
            raise ValueError('Configure DINO_API_KEY privately. No request sent.')
        try:
            response = send(path, token)
        except UnexpectedCharge as err:
            raise ValueError(str(err)) from None
        except ValueError as err:
            # Preserve only the fixed HTTP status message rather than echoing response text.
            if re.fullmatch(r'Dino returned HTTP [0-9]{3}\. Check access and usage before another request\.', str(err)):
                raise
            raise ValueError('Invalid or oversized response. Nothing saved. No retries.') from None
        result=validate(response,a.league,a.books,a.event,token)
        with a.output.open('x',encoding='utf-8') as f:
            json.dump(result,f,ensure_ascii=False,indent=2)
        if result.get('note'):
            print(result['note'])
        print('Snapshot saved. Use the saved file for rendering without further API calls.')
    except (OSError,ValueError,TypeError,KeyError,AttributeError,http.client.HTTPException) as err:
        reason=str(err) if type(err) is ValueError else 'Request or save failed. Verify the output and account usage before retrying.'
        p.error(reason)

if __name__=='__main__':
    main()
