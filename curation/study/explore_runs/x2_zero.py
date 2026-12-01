"""eval_clips with a zero action (the reference played open loop): the no-training baseline of X2 step 1."""
import os
import sys, os
sys.path.insert(0, (os.environ["OPENDUCK_ROOT"]+"/open-duck-curation/curation/eval")); sys.path.insert(0, os.getcwd())
import eval_clips as E, jax.numpy as jp
def zero(ckpt, env):
    n = env.action_size
    return lambda obs, key: (jp.zeros(n), {})
E.load_policy = zero
E.main()
