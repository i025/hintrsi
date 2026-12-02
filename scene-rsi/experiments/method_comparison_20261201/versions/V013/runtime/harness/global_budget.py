"""Shared observed-cost and request-reservation ledger for a small RSI pilot.

Tokens are reported usage, not a provider-enforced hard limit. Controllers
must call check() while their sessions run and stop their own processes if it
raises. Register every model session, including preflights, before launching.
"""
import fcntl
import json
from pathlib import Path
import time


class BudgetExceeded(Exception):
    pass


def rows(path):
    path=Path(path)
    if not path.exists():return []
    return [json.loads(line) for line in path.read_text().splitlines(keepends=True) if line.endswith('\n')]


class GlobalBudget:
    def __init__(self,path,calls=1000,tokens=12000000,reserved_calls=300,reserved_tokens=3600000):
        self.path=Path(path).resolve();self.path.parent.mkdir(parents=True,exist_ok=True)
        self.lock_path=self.path.with_name(self.path.name+'.lock')
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if not self.path.exists():
                self._write({'phase':'development','limits':{'calls':calls,'tokens':tokens},
                    'reserve':{'calls':reserved_calls,'tokens':reserved_tokens},'sessions':{},'external':{},'events':[]})

    def _read(self):return json.loads(self.path.read_text())

    def _write(self,data):
        temporary=self.path.with_name(self.path.name+'.tmp')
        temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        temporary.replace(self.path)

    @staticmethod
    def _limits(data):
        reserved=data['reserve'] if data['phase']=='development' else {'calls':0,'tokens':0}
        return {key:data['limits'][key]-reserved[key] for key in ['calls','tokens']}

    @staticmethod
    def _observe(data):
        calls=tokens=missing=possible=unlogged=unbounded=0;occupied=0;breakdown=[]
        for path,entry in data['sessions'].items():
            bridge=Path(path)/'bridge'
            request_log=bridge/'model_requests.jsonl'
            requests=rows(request_log);usage=rows(bridge/'token_usage.jsonl')
            reported={row.get('request_id') for row in usage if row.get('request_id') is not None}
            unknown=sum(row.get('request_id') not in reported for row in requests)
            observed=len(requests)
            accounted=sum(row.get('usage',{}).get('input_tokens',0)+row.get('usage',{}).get('output_tokens',0) for row in usage)
            logs_available=request_log.exists() and (not request_log.stat().st_size or request_log.read_bytes().endswith(b'\n'))
            slots=max(entry['reserved_calls'],observed) if entry['status']=='active' or not logs_available else observed
            unlogged+=int(entry['status']!='active' and not logs_available)
            unbounded+=int(entry['status']!='active' and not logs_available and not entry['reserved_calls'])
            calls+=observed;tokens+=accounted;missing+=unknown;occupied+=slots
            breakdown.append({'source':path,'condition':entry['condition'],'purpose':entry['purpose'],
                'status':entry['status'],'calls':observed,'reported_tokens':accounted,'requests_without_usage':unknown,
                'request_log_complete':logs_available,'occupied_call_slots':slots})
        for name,entry in data['external'].items():
            calls+=entry['calls'];tokens+=entry['reported_tokens'] or 0
            missing+=entry['requests_without_usage'];possible+=entry.get('possible_additional_attempts',0)
            slots=entry['calls']+entry.get('possible_additional_attempts',0);occupied+=slots
            breakdown.append({'source':name,'condition':entry['condition'],'purpose':entry['purpose'],
                'status':entry['status'],'calls':entry['calls'],'reported_tokens':entry['reported_tokens'],
                'requests_without_usage':entry['requests_without_usage'],'possible_additional_attempts':entry.get('possible_additional_attempts',0),'occupied_call_slots':slots,
                'evidence':entry['evidence']})
        return {'phase':data['phase'],'calls':calls,'reported_tokens':tokens,'requests_without_usage':missing,
            'possible_additional_attempts':possible,'completed_sessions_without_complete_request_log':unlogged,
            'unbounded_sessions_without_request_log':unbounded,
            'usage_is_lower_bound':missing>0 or possible>0 or unlogged>0,'occupied_call_slots':occupied,'active_limits':GlobalBudget._limits(data),
            'global_limits':data['limits'],'reserved_for_validation_migration':data['reserve'],
            'sessions':breakdown,
            'limitations':'Reported tokens exclude unreported usage; in-flight calls and delayed reports may exceed observed limits.'}

    def observe(self):
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return self._observe(self._read())

    def check(self):
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read();observed=self._observe(data);limits=observed['active_limits']
            if data.get('budget_stop'):raise BudgetExceeded(data['budget_stop']['reason'])
            if observed['unbounded_sessions_without_request_log']:
                raise BudgetExceeded('An earlier session has no request log or recorded upper bound')
            # A reserved final request may finish exactly at the call cap.
            if observed['calls']>limits['calls'] or observed['reported_tokens']>=limits['tokens']:
                raise BudgetExceeded('Observed '+observed['phase']+' request or reported-token limit reached')
            return observed

    def check_reservation(self,max_calls):
        """Check before dispatch; the SDK supervisor still reserves atomically."""
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read();observed=self._observe(data);limits=self._limits(data)
            if data.get('budget_stop'):raise BudgetExceeded(data['budget_stop']['reason'])
            if observed['unbounded_sessions_without_request_log']:
                raise BudgetExceeded('An earlier session has no request log or recorded upper bound')
            if observed['occupied_call_slots']+max_calls>limits['calls'] or observed['reported_tokens']>=limits['tokens']:
                raise BudgetExceeded('Insufficient '+data['phase']+' budget for this session')
            return observed

    def reserve(self,session,condition,purpose,max_calls):
        session=str(Path(session).resolve())
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read();observed=self._observe(data)
            if session in data['sessions']:raise ValueError('Session is already registered: '+session)
            if type(max_calls) is not int or max_calls<1:raise ValueError('Reserve a positive request maximum')
            if data['phase']=='validation_migration' and purpose=='development':
                raise ValueError('Development sessions cannot start after the reserve is opened')
            if data.get('budget_stop'):raise BudgetExceeded(data['budget_stop']['reason'])
            if observed['unbounded_sessions_without_request_log']:
                raise BudgetExceeded('An earlier session has no request log or recorded upper bound')
            limits=self._limits(data)
            if observed['occupied_call_slots']+max_calls>limits['calls'] or observed['reported_tokens']>=limits['tokens']:
                reason='Insufficient '+data['phase']+' budget for this session'
                data['budget_stop']={'reason':reason,'session':session,'at':time.time()}
                data['events'].append(dict(data['budget_stop'],event='reservation_denied'))
                self._write(data)
                raise BudgetExceeded(reason)
            data['sessions'][session]={'condition':condition,'purpose':purpose,'reserved_calls':max_calls,
                'status':'active','registered_at':time.time()}
            self._write(data)
            return self._observe(data)

    def finish(self,session,status,detail=None):
        session=str(Path(session).resolve())
        if status not in ['completed','failed','interrupted']:raise ValueError('Record the actual session stop status')
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read();entry=data['sessions'][session]
            if entry['status']!='active':raise ValueError('Session has already ended')
            entry.update(status=status,detail=detail,finished_at=time.time());self._write(data)
            return self._observe(data)

    def register_finished_session(self,session,condition,purpose,status,detail=None):
        """Include an already completed SDK preflight without inventing its reservation."""
        session=str(Path(session).resolve())
        if status not in ['completed','failed','interrupted']:raise ValueError('Record the actual session stop status')
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read()
            if session in data['sessions']:raise ValueError('Session is already registered: '+session)
            data['sessions'][session]={'condition':condition,'purpose':purpose,'reserved_calls':0,
                'status':status,'detail':detail,'registered_at':time.time()}
            self._write(data)
            return self._observe(data)

    def register_external(self,name,condition,purpose,calls,reported_tokens,requests_without_usage,evidence,status,possible_additional_attempts=0):
        """Record a finished CLI probe that lacks SDK-shaped session logs."""
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read()
            if name in data['external']:raise ValueError('External record already exists: '+name)
            data['external'][name]={'condition':condition,'purpose':purpose,'calls':calls,
                'reported_tokens':reported_tokens,'requests_without_usage':requests_without_usage,
                'possible_additional_attempts':possible_additional_attempts,
                'evidence':str(evidence),'status':status,'registered_at':time.time()}
            self._write(data)
            return self._observe(data)

    def advance_to_validation(self):
        with self.lock_path.open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);data=self._read()
            if data['phase']!='development':raise ValueError('Validation phase already opened')
            if any(row['status']=='active' for row in data['sessions'].values()):
                raise ValueError('Finish all development sessions before opening the reserve')
            data.pop('budget_stop',None)
            data['phase']='validation_migration';data['events'].append({'event':'reserve_opened','at':time.time()})
            self._write(data)
            return self._observe(data)
