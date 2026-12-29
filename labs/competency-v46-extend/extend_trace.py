"""Experimental, bounded ADDX/SUBX register trace diagnostics.
No execution of submitted code, memory addressing, active routing or training.
"""
from extended_ccr import extended_ccr as direct
from arm64_extend_lowering import extended_ccr as lowered, merge_data_register

MAX_STEPS = 32
MASK32 = (1 << 32)-1
FLAGS = ("X", "N", "Z", "V", "C")


def _int(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def _state(state):
    if (type(state) not in (tuple,list) or len(state) != 2 or
            type(state[0]) not in (tuple,list) or len(state[0]) != 8 or
            type(state[1]) not in (tuple,list) or len(state[1]) != 5 or
            not all(_int(x,MASK32) for x in state[0]) or
            not all(_int(x,1) for x in state[1])):
        raise ValueError("invalid state")
    return tuple(state[0]), tuple(state[1])


def _program(program):
    if type(program) not in (tuple,list) or not 1 <= len(program) <= MAX_STEPS:
        raise ValueError("invalid program length")
    output=[]
    for ins in program:
        if (type(ins) not in (tuple,list) or len(ins)!=4 or
                type(ins[0]) is not str or ins[0] not in ("ADDX","SUBX") or
                type(ins[1]) is not int or ins[1] not in (8,16,32) or
                not _int(ins[2],7) or not _int(ins[3],7)):
            raise ValueError("invalid instruction")
        output.append(tuple(ins))
    return tuple(output)


def _step(state, ins, arithmetic, merge):
    regs, flags=state
    op,n,src,dst=ins
    mask=(1<<n)-1
    # Read both operands from the same prestate, including src==dst.
    result,new_flags=arithmetic(op,n,regs[src]&mask,regs[dst]&mask,flags[0],flags[2])
    new_reg=merge(regs[dst],result,n)
    return regs[:dst]+(new_reg,)+regs[dst+1:],new_flags


def _direct_merge(old, low, n):
    # Independent from lowering's bit-mask merge.
    unit=1<<n
    return (old//unit)*unit+low


def proposal_trace(initial, program):
    """Emit the translated instruction-model poststate at each step."""
    state=_state(initial); instructions=_program(program)
    out=[]
    for ins in instructions:
        state=_step(state,ins,lowered,merge_data_register)
        out.append(state)
    return tuple(out)


def _proposed(initial, program, trace):
    state=_state(initial); instructions=_program(program)
    if type(trace) not in (tuple,list) or len(trace)!=len(instructions):
        raise ValueError("incomplete or excess trace")
    # Validate entire shape before accepting anything; never coerce booleans,
    # floats or string operands or execute arbitrary instructions.
    return state,instructions,tuple(_state(x) for x in trace)


def _differences(want, got):
    return tuple([f"D{i}" for i,(a,b) in enumerate(zip(want[0],got[0])) if a!=b]+
                 [k for k,a,b in zip(FLAGS,want[1],got[1]) if a!=b])


def final_only(initial, program, trace):
    """Diagnostic baseline: same strict shape, only final semantic equality.
    Not production code and cannot establish intermediate equivalence.
    """
    state,instructions,trace=_proposed(initial,program,trace)
    for ins in instructions:
        state=_step(state,ins,direct,_direct_merge)
    return state==trace[-1]


def verify_trace(initial, program, trace):
    """Compare every poststate against the direct oracle, first divergence.
    The input is structured numbers only; the verdict reports field names,
    not model text. On malformed input raises ValueError; no partial success.
    """
    state,instructions,trace=_proposed(initial,program,trace)
    for i,(ins,got) in enumerate(zip(instructions,trace)):
        state=_step(state,ins,direct,_direct_merge)
        if state!=got:
            return {"verified":False,"first_step":i,"fields":_differences(state,got)}
    return {"verified":True,"first_step":None,"fields":()}
