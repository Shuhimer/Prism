"""Real HiGHS LP/MILP with explicit objectives, bounds and every source constraint."""
import numpy as np
from scipy.optimize import linprog,milp,Bounds,LinearConstraint
from .contracts import fail


def run(frame,request,p,result):
    features=request.features;x=frame[features].to_numpy(dtype=float);rhs=frame[request.target].to_numpy(dtype=float)
    if not np.isfinite(rhs).all() or np.max(np.abs(x),initial=0)>1e12 or np.max(np.abs(rhs),initial=0)>1e12:fail('Use finite constraint values with absolute magnitude at most 1e12; rescale the system consistently.')
    relations=frame[request.group].astype(str).str.strip().tolist() if request.group else ['<=']*len(frame)
    aliases={'<=':'<=','≤':'<=','le':'<=','=':'=','==':'=','eq':'=','>=':'>=','≥':'>=','ge':'>='}
    if any(value not in aliases for value in relations):fail('Constraint relations must be <=, =, >= (or le/eq/ge).')
    relations=[aliases[value] for value in relations]
    costs=np.array([request.objective.get(name,0.) for name in features],dtype=float);sign=-1 if p['direction']=='maximize' else 1
    lower=np.full(len(features),p['lower_bound']);upper=np.full(len(features),p['upper_bound'] if p['use_upper_bound'] else np.inf)
    if request.method=='mixed_integer_programming':
        if not request.integer_features:fail('Select at least one integer decision variable for MILP.')
        integrality=np.array([int(name in request.integer_features) for name in features])
        lo=np.array([value if relation in ['=','>='] else -np.inf for value,relation in zip(rhs,relations)])
        hi=np.array([value if relation in ['=','<='] else np.inf for value,relation in zip(rhs,relations)])
        solved=milp(sign*costs,integrality=integrality,bounds=Bounds(lower,upper),constraints=LinearConstraint(x,lo,hi),options={'time_limit':p['time_limit']})
    else:
        equal=np.array([relation=='=' for relation in relations]);ineq=~equal;directions=np.array([-1 if relation=='>=' else 1 for relation in relations])
        solved=linprog(sign*costs,A_ub=x[ineq]*directions[ineq,None] if ineq.any() else None,b_ub=rhs[ineq]*directions[ineq] if ineq.any() else None,
                       A_eq=x[equal] if equal.any() else None,b_eq=rhs[equal] if equal.any() else None,
                       bounds=list(zip(lower,upper)),method='highs',options={'time_limit':p['time_limit']})
    result['metrics']=[{'label':'Solver status code','value':int(solved.status)},{'label':'Proven optimal','value':bool(solved.success)},{'label':'Constraints','value':len(frame)},{'label':'Decision variables','value':len(features)}]
    result['notes'].append(str(solved.message))
    if solved.x is not None and np.isfinite(solved.x).all():
        values=np.asarray(solved.x);residual=x@values-rhs;tolerance=1e-6*(1+np.abs(rhs))
        feasible=bool(np.all(np.where(np.array(relations)=='=',np.abs(residual)<=tolerance,np.where(np.array(relations)=='<=',residual<=tolerance,-residual<=tolerance))))
        feasible=feasible and bool(np.all(values>=lower-1e-6*(1+np.abs(lower))) and np.all(values<=upper+1e-6*np.maximum(1,np.abs(upper))))
        if request.method=='mixed_integer_programming':feasible=feasible and bool(np.all(np.abs(values[integrality==1]-np.rint(values[integrality==1]))<=1e-6))
        if not feasible:fail('Solver did not provide a feasible constraint solution within numeric tolerance.')
        rows=[{'variable':name,'objective_coefficient':float(costs[i]),'solution':float(values[i]),'lower_bound':float(lower[i]),'upper_bound':float(upper[i]) if np.isfinite(upper[i]) else None,'integer':bool(name in request.integer_features and request.method=='mixed_integer_programming')} for i,name in enumerate(features)]
        result['tables']=[{'title':'Decision solution','columns':list(rows[0]),'rows':rows}]
        result['metrics'].append({'label':'Objective value','value':float(costs@values)})
        result['plot']={'kind':'bar','data':[{'label':row['variable'],'value':row['solution']} for row in rows]}
        if not solved.success:result['notes'].append('The solver stopped with a feasible incumbent; optimality was not proven.')
    else:result['notes'].append('No finite feasible decision vector is available. Infeasibility/unboundedness/time-limit status is retained; no solution is fabricated.')
    result['notes'].append('Every dataset row is a constraint, not a sampled observation. Objective and constraints must have compatible units. Solver feasibility/optimality is numerical and model-conditional.')
    return result
