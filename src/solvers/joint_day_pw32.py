"""E025: only algorithmic change is partial_width=32; add per-day diagnostics.

The original JointDayBeamSolver implementation remains byte-for-byte unchanged.
Diagnostic bookkeeping has some overhead inside the parent's soft wall-clock cap.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import time

from .joint_day_beam import JointDayBeamSolver


def action_digest(actions):
    return hashlib.sha256(json.dumps(actions,separators=(',',':')).encode()).hexdigest()


class JointDayPW32Solver(JointDayBeamSolver):
    def __init__(self, name='JointDayPW32', width=16, partial_width=32,
                 rollout_every=16, rollout_candidates=4, refuel_count=1,
                 time_fraction=0.8, time_limit=None, seed=0):
        super().__init__(name=name,width=width,partial_width=partial_width,
                         rollout_every=rollout_every,rollout_candidates=rollout_candidates,
                         refuel_count=refuel_count,time_fraction=time_fraction,
                         time_limit=time_limit,seed=seed)
        self.daily_diagnostics=[]

    def _complete(self, ctx, node, policy, deadline):
        prefix_step=node.state.t
        done=super()._complete(ctx,node,policy,deadline)
        item=dict(prefix_step=prefix_step,policy=policy,completed=done is not None)
        if done is not None:
            score=ctx.score(done.state)
            item['score']=score
            if self._trace_best_score is None or score>self._trace_best_score:
                self._trace_best_score=score
                self._trace_best_digest=action_digest(self._actions(done))
                self._trace_best_origin='initial_greedy' if prefix_step==0 else 'beam_completion'
                self._trace_best_prefix=prefix_step
        self._trace_completions.append(item)
        return done

    def solve_day(self, day, day_state, board, team_config):
        if day==0:
            self.daily_diagnostics=[]
        self._trace_completions=[]
        self._trace_best_score=None
        self._trace_best_digest=None
        self._trace_best_origin=None
        self._trace_best_prefix=None
        before=set(self.collected_brands_all_match) if day else set()
        initial=asdict(day_state)
        started=time.perf_counter()
        actions=super().solve_day(day,day_state,board,team_config)
        elapsed=time.perf_counter()-started
        if all(command<0 for route in actions for command in route):
            origin,prefix='all_wait',None
        elif action_digest(actions)==self._trace_best_digest:
            origin=self._trace_best_origin
            prefix=self._trace_best_prefix
        else:
            raise RuntimeError('Diagnostic origin did not match the selected plan')
        initial_scores=[tuple(x['score']) for x in self._trace_completions if x['completed'] and x['prefix_step']==0]
        self.daily_diagnostics.append(dict(day=day,steps=board.day_steps[day],
            observation=initial,seen_before=sorted(before),actions=actions,
            elapsed_seconds=elapsed,origin=origin,winning_prefix_step=prefix,
            best_initial_score=max(initial_scores) if initial_scores else None,
            score=self.last_diagnostics['score'],search=dict(self.last_diagnostics),
            completions=list(self._trace_completions)))
        return actions
