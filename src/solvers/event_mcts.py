"""E026: event-driven team MCTS; greedy, beam-rollout and suffix-beam variants.

Physics and final validation reuse E024's tested frame kernel, not its search.
A supplier commits to one station for the day. Patrol macro actions commit to
complete paths; all vehicles execute concurrently until a patrol needs dispatch.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import heapq
import math
import random
import time

from .base import BaseSolver
from .joint_day_beam import DayContext, Node, JointDayBeamSolver, WAIT, CONTINUE, INF
from ..core.simulator import HexudonSimulator


@dataclass(frozen=True)
class Choice:
    kind: str
    target: int
    route: tuple[int, ...]
    rank: tuple


@dataclass
class Event:
    frame: Node
    routes: tuple[tuple[int, ...] | None, ...]
    stations: tuple[int, ...]


class EventContext:
    def __init__(self, ctx):
        self.ctx = ctx
        self.trees = {}
        self.path_cache = {}
        self.options_cache = {}
        self.events = self.ticks = 0
        # Candidate stations: supplier starts and spot/start medoids. Fixed per day.
        starts = [ctx.initial.cars[i].pos for i in ctx.patrols]
        anchors = list(dict.fromkeys(ctx.spots + tuple(starts)))
        spot_medoid = min(anchors, key=lambda p:sum(ctx.distances(p)[q] for q in ctx.spots)) if anchors else None
        start_medoid = min(anchors, key=lambda p:sum(ctx.distances(p)[q] for q in starts)) if anchors else None
        self.depots = tuple(dict.fromkeys([ctx.initial.cars[i].pos for i in ctx.suppliers]
                                         + [p for p in (spot_medoid, start_medoid) if p is not None]))
        self.root = Event(Node(ctx.initial), (None,)*len(ctx.roles), (-1,)*len(ctx.roles))

    def actor(self, event):
        # Assign supplier stations first, then idle patrols; assignment consumes no time.
        for i in self.ctx.suppliers + self.ctx.patrols:
            if event.routes[i] is None and not event.frame.state.cars[i].remaining:
                return i
        return None

    def path(self, start, target, metric):
        """Three static path families: fastest, mixed and fuel-first, SOURCE costs."""
        key = target, metric
        ctx = self.ctx
        if key not in self.trees:
            dist = [math.inf]*len(ctx.neighbors); nxt = [None]*len(dist)
            dist[target] = 0
            queue = [(0,target)]
            while queue:
                value,p = heapq.heappop(queue)
                if value != dist[p]:
                    continue
                for q in ctx.reverse[p]:
                    weight = ctx.steps[q] + metric*ctx.fuels[q]
                    alt = value+weight
                    if alt < dist[q]:
                        dist[q]=alt
                        nxt[q]=next((d,p) for d,n in ctx.neighbors[q] if n==p)
                        heapq.heappush(queue,(alt,q))
            self.trees[key] = dist,nxt
        cache_key = start,target,metric
        if cache_key not in self.path_cache:
            _,nxt = self.trees[key]
            p=start; route=[];steps=fuel=0
            while p != target:
                item=nxt[p]
                if item is None:
                    self.path_cache[cache_key]=None
                    break
                d,q=item;route.append(d);steps+=ctx.steps[p];fuel+=ctx.fuels[p];p=q
            else:
                self.path_cache[cache_key]=(tuple(route),steps,fuel)
        return self.path_cache[cache_key]

    def choices(self, event):
        ctx=self.ctx; state=event.frame.state; i=self.actor(event)
        if i is None or state.t>=ctx.S:
            return ()
        cache_key=state,event.routes,event.stations,i
        if cache_key in self.options_cache:
            return self.options_cache[cache_key]
        car=state.cars[i];remain=ctx.S-state.t; options=[]
        if i in ctx.suppliers:
            for p in self.depots:
                route,steps,_=self.path(car.pos,p,0)
                if steps<=remain:
                    rank=(-sum(ctx.distances(p)[c.pos] for j,c in enumerate(state.cars) if j in ctx.patrols)-steps,)
                    options.append(Choice('station',p,route,rank))
            # Staying at the current cell is always feasible.
            if not options:
                options=[Choice('station',car.pos,(),(0,))]
        else:
            for k,p in enumerate(ctx.spots):
                if not state.stocks[k] or state.picked[i] & (1<<k):
                    continue
                bit=ctx.bits[k];priority=2 if not bit & (ctx.seen|state.brands) else 1 if not bit & state.brands else 0
                for metric in (0,2,1000000):
                    path=self.path(car.pos,p,metric)
                    if path is None:
                        continue
                    route,steps,fuel=path
                    if max(1,steps)>remain or fuel>car.fuel:
                        continue
                    # Avoid promising the same last stock to several assigned cars.
                    claimed=sum(bool(j!=i and event.routes[j] is not None and event.routes[j]
                                and self.endpoint(state.cars[j],event.routes[j])==p) for j in ctx.patrols)
                    rank=(priority,-int(claimed>=state.stocks[k]),-max(1,steps),-fuel)
                    options.append(Choice('udon',p,route or (WAIT,),rank))
            for j in ctx.suppliers:
                p=event.stations[j]
                if p<0:
                    continue
                for metric in (0,2,1000000):
                    path=self.path(car.pos,p,metric)
                    if path is None:
                        continue
                    route,steps,fuel=path
                    if max(1,steps)<=remain and fuel<=car.fuel and car.fuel<ctx.board.fuel_limits:
                        # Prioritize refuelling only when direct useful visits are exhausted.
                        options.append(Choice('refuel',p,route or (WAIT,),(-1,0,-max(1,steps),-fuel)))
            options.append(Choice('wait',car.pos,(WAIT,),(-2,0,-1,0)))
        unique={}
        for a in options:
            unique.setdefault((a.kind,a.target,a.route),a)
        out=tuple(sorted(unique.values(),key=lambda a:a.rank,reverse=True))
        # Cache is bounded per day; diagnostic states retain no cache references.
        if len(self.options_cache)>4096:
            self.options_cache.clear()
        self.options_cache[cache_key]=out
        return out

    def endpoint(self, car, route):
        p=car.target if car.remaining else car.pos
        for d in route:
            if d>=0:
                p=next(q for direction,q in self.ctx.neighbors[p] if direction==d)
        return p

    def apply(self, event, choice, deadline=math.inf):
        ctx=self.ctx; i=self.actor(event)
        routes=list(event.routes);stations=list(event.stations)
        routes[i]=choice.route
        if choice.kind=='station':
            stations[i]=choice.target
        node=event.frame
        if self.actor(Event(node,tuple(routes),tuple(stations))) is not None:
            return Event(node,tuple(routes),tuple(stations))
        while node.state.t<ctx.S:
            if time.perf_counter()>=deadline:
                return None
            actions=[]
            for j,car in enumerate(node.state.cars):
                if car.remaining:
                    actions.append(CONTINUE)
                elif routes[j]:
                    command=routes[j][0]
                    if command not in ctx.legal(node.state,j):
                        raise RuntimeError('Committed macro path became illegal')
                    routes[j]=routes[j][1:]
                    actions.append(command)
                else:
                    actions.append(WAIT)
            node=Node(ctx.advance(node.state,tuple(actions)),node,tuple(actions));self.ticks+=1
            for j in ctx.patrols:
                if not routes[j] and not node.state.cars[j].remaining:
                    routes[j]=None
            out=Event(node,tuple(routes),tuple(stations))
            if self.actor(out) is not None:
                self.events+=1
                return out
        return Event(node,tuple(routes),tuple(stations))

    def complete(self, event, rng, deadline, randomized=True):
        while event.frame.state.t<self.ctx.S:
            if time.perf_counter()>=deadline:
                return None
            options=self.choices(event)
            n=min(3,len(options))
            index=rng.randrange(n) if randomized and n>1 and rng.random()<.2 else 0
            event=self.apply(event,options[index],deadline)
            if event is None:
                return None
        return event


@dataclass
class Tree:
    event: Event
    parent: Tree | None = None
    choice: Choice | None = None
    children: list = field(default_factory=list)
    untried: list | None = None
    visits: int = 0
    value: float = 0.


class EventMCTSSolver(BaseSolver):
    def __init__(self,name='EventMCTS',mode='greedy',iterations=128,beam_width=3,
                 beam_depth=2,branching=3,exploration=.2,refuel_count=1,
                 time_fraction=.3,time_limit=3.,seed=0):
        super().__init__(name)
        if mode not in ('greedy','beam_rollout','beam_polish'):
            raise ValueError('Unknown MCTS mode')
        for x in (iterations,beam_width,beam_depth,branching):
            if isinstance(x,bool) or not isinstance(x,int) or x<1:
                raise ValueError('Search counts must be positive integers')
        if refuel_count!=1:
            raise ValueError('E026 baseline requires exactly one supplier')
        if not math.isfinite(exploration) or exploration<0:
            raise ValueError('Invalid exploration')
        if not math.isfinite(time_fraction) or not 0<time_fraction<=1:
            raise ValueError('Invalid time fraction')
        if time_limit is not None and (not math.isfinite(time_limit) or time_limit<=0):
            raise ValueError('Invalid time limit')
        if not math.isfinite(time_fraction) or not 0<time_fraction<=1:
            raise ValueError('Invalid time_fraction')
        if time_limit is not None and (not math.isfinite(time_limit) or time_limit<=0):
            raise ValueError('Invalid time_limit')
        self.mode=mode;self.iterations=iterations;self.beam_width=beam_width
        self.beam_depth=beam_depth;self.branching=branching;self.exploration=exploration
        self.refuel_count=refuel_count;self.time_fraction=time_fraction;self.time_limit=time_limit;self.seed=int(seed)
        self.collected_brands_all_match=set();self.daily_diagnostics=[]
        self.capped_days=self.fallback_days=0

    @staticmethod
    def reward(ctx,score):
        """Preserves individual terminal order, not lexicographic expectations."""
        brands=len(set(ctx.bits));parts=sum(min(s.max_stocks,len(ctx.patrols)) for s in ctx.board.spots)
        a,b,c=score
        ceiling=(brands*(brands+1)+brands)*(parts+1)+parts
        return ((a*(brands+1)+b)*(parts+1)+c)/(ceiling or 1)

    def select_agent_types(self,board,initial_agents):
        if len(initial_agents)<2:
            raise ValueError('At least one patrol and one supplier required')
        return [0]*(len(initial_agents)-1)+[1]

    def reward(self,ctx,score):
        # Exact mixed-radix order for individual outcomes, normalized to [0,1].
        # UCT averages these scalars: expected utility is not a risk-free lex guarantee.
        brands=len(set(ctx.bits));parts=sum(min(s,len(ctx.patrols)) for s in ctx.initial.stocks)
        code=(score[0]*(brands+1)+score[1])*(parts+1)+score[2]
        maximum=(brands*(brands+1)+brands)*(parts+1)+parts
        return code/max(1,maximum)

    def solve_day(self,day,day_state,board,team_config):
        start=time.perf_counter()
        if day!=day_state.day:
            raise ValueError('Day and observation disagree')
        if day==0:
            self.collected_brands_all_match.clear();self.daily_diagnostics=[]
            self.capped_days=self.fallback_days=0
        budget=self.time_fraction*board.day_seconds[day] if board.day_seconds else math.inf
        if self.time_limit is not None:
            budget=min(budget,self.time_limit)
        deadline=start+budget
        ctx=DayContext(board,day_state,self.collected_brands_all_match);ec=EventContext(ctx)
        rng=random.Random(self.seed+1000003*day)
        best=ec.root;origin='all_wait'
        while best.frame.state.t<ctx.S:
            frame=best.frame
            a=tuple(CONTINUE if c.remaining else WAIT for c in frame.state.cars)
            best=Event(Node(ctx.advance(frame.state,a),frame,a),best.routes,best.stations)
        best_score=ctx.score(best.frame.state)
        completed=beam_calls=beam_completed=0; elites=[];curve=[]

        def consider(done,source,prefix):
            nonlocal best,best_score,origin,completed
            if done is None:
                return
            completed+=1;score=ctx.score(done.frame.state)
            if source=='mcts':
                elites.append((score,prefix))
                elites.sort(key=lambda x:x[0],reverse=True)
                del elites[8:]
            if score>best_score:
                best=done;best_score=score;origin=source
                curve.append(dict(seconds=round(time.perf_counter()-start,6),score=list(score),origin=source))

        initial=ec.complete(ec.root,rng,deadline,False)
        consider(initial,'initial_greedy',ec.root)
        initial_score=ctx.score(initial.frame.state) if initial is not None else None

        def beam_finish(prefix,depth):
            nonlocal beam_calls,beam_completed
            beam_calls+=1;frontier=[prefix];answer=None;answer_score=(-1,-1,-1)
            for _ in range(depth):
                expanded=[]
                for event in frontier:
                    if time.perf_counter()>=deadline:
                        return answer
                    if event.frame.state.t==ctx.S:
                        expanded.append(event);continue
                    for choice in ec.choices(event)[:self.branching]:
                        child=ec.apply(event,choice,deadline)
                        if child is not None:
                            expanded.append(child)
                if not expanded:
                    break
                unique={}
                for e in expanded:
                    unique.setdefault((e.frame.state,e.routes,e.stations),e)
                # Ranking uses E024 heuristic only within the small suffix beam.
                frontier=sorted(unique.values(),key=lambda e:ctx.evaluate(e.frame.state)[1],reverse=True)[:self.beam_width]
            for event in frontier:
                done=ec.complete(event,rng,deadline,False)
                if done is not None:
                    beam_completed+=1
                    if ctx.score(done.frame.state)>answer_score:
                        answer=done;answer_score=ctx.score(done.frame.state)
            return answer

        root=Tree(ec.root);completed_iterations=0
        tree_limit=self.iterations if self.mode!='beam_polish' else max(1,3*self.iterations//4)
        tree_deadline=deadline if self.mode!='beam_polish' else start+.7*budget
        for iteration in range(tree_limit):
            if time.perf_counter()>=tree_deadline:
                break
            node=root
            while node.event.frame.state.t<ctx.S:
                if time.perf_counter()>=tree_deadline:
                    break
                if node.untried is None:
                    node.untried=list(ec.choices(node.event))
                width=2+int(2*math.sqrt(node.visits))
                if node.untried and len(node.children)<width:
                    # First greedy choice, then alternate ranked and random unseen actions.
                    index=0 if not node.children or len(node.children)%2==0 else rng.randrange(len(node.untried))
                    choice=node.untried.pop(index)
                    event=ec.apply(node.event,choice,tree_deadline)
                    if event is None:
                        break
                    child=Tree(event,node,choice=choice);node.children.append(child);node=child
                    break
                if not node.children:
                    break
                node=max(node.children,key=lambda ch:(ch.value/ch.visits+self.exploration*math.sqrt(math.log(max(1,node.visits))/ch.visits)) if ch.visits else math.inf)
            if time.perf_counter()>=tree_deadline:
                break
            done=beam_finish(node.event,self.beam_depth) if self.mode=='beam_rollout' else ec.complete(node.event,rng,tree_deadline)
            if done is None:
                break
            consider(done,'mcts',node.event);reward=self.reward(ctx,ctx.score(done.frame.state))
            completed_iterations+=1
            while node is not None:
                node.visits+=1;node.value+=reward;node=node.parent
        if self.mode=='beam_polish':
            prefixes=[ec.root];seen={(ec.root.frame.state,ec.root.routes,ec.root.stations)}
            for _,prefix in elites:
                key=prefix.frame.state,prefix.routes,prefix.stations
                if key not in seen:
                    prefixes.append(prefix);seen.add(key)
                if len(prefixes)>=4:
                    break
            for prefix in prefixes:
                if time.perf_counter()>=deadline:
                    break
                done=beam_finish(prefix,3*self.beam_depth)
                consider(done,'beam_polish',prefix)
        capped=time.perf_counter()>=deadline
        self.capped_days+=int(capped)
        actions=JointDayBeamSolver._actions(best.frame)
        check=HexudonSimulator.from_day_state(board,day_state).simulate_day(actions)
        if not check.valid:
            raise RuntimeError('Event MCTS invalid: '+check.error_message)
        actual=(len(check.brands_collected_today-self.collected_brands_all_match),len(check.brands_collected_today),check.servings_collected_today)
        if actual!=best_score:
            raise RuntimeError(f'Event MCTS simulator mismatch: {actual} != {best_score}')
        seen_before=sorted(self.collected_brands_all_match)
        self.collected_brands_all_match.update(check.brands_collected_today)
        self.daily_diagnostics.append(dict(day=day,mode=self.mode,score=list(best_score),best_initial_score=list(initial_score) if initial_score is not None else None,
            origin=origin,iterations=completed_iterations,completions=completed,beam_calls=beam_calls,beam_completions=beam_completed,
            root_children=[dict(kind=c.choice.kind,target=c.choice.target,visits=c.visits,mean_reward=c.value/c.visits if c.visits else None) for c in root.children],
            observation=asdict(day_state),seen_before=seen_before,actions=actions,
            events=ec.events,ticks=ec.ticks,capped=capped,elapsed_seconds=round(time.perf_counter()-start,6),improvements=curve))
        return actions


class MCTSGreedySolver(EventMCTSSolver):
    def __init__(self,name='MCTSGreedy',iterations=128,beam_width=3,beam_depth=2,branching=3,exploration=.2,refuel_count=1,time_fraction=.3,time_limit=3.,seed=0):
        super().__init__(name,'greedy',iterations,beam_width,beam_depth,branching,exploration,refuel_count,time_fraction,time_limit,seed)


class MCTSBeamRolloutSolver(EventMCTSSolver):
    def __init__(self,name='MCTSBeamRollout',iterations=128,beam_width=3,beam_depth=2,branching=3,exploration=.2,refuel_count=1,time_fraction=.3,time_limit=3.,seed=0):
        super().__init__(name,'beam_rollout',iterations,beam_width,beam_depth,branching,exploration,refuel_count,time_fraction,time_limit,seed)


class MCTSBeamPolishSolver(EventMCTSSolver):
    def __init__(self,name='MCTSBeamPolish',iterations=128,beam_width=3,beam_depth=2,branching=3,exploration=.2,refuel_count=1,time_fraction=.3,time_limit=3.,seed=0):
        super().__init__(name,'beam_polish',iterations,beam_width,beam_depth,branching,exploration,refuel_count,time_fraction,time_limit,seed)
