import json
S=json.load(open('builds/monaco/yachts/berths.json'))
C=S['cols']; y0=S['y0']
W=set(map(tuple,S['water']))
OLD={'white_concrete','smooth_quartz','light_gray_concrete','black_concrete','blue_concrete','smooth_quartz_slab','gray_stained_glass','stripped_birch_wood','iron_bars','air','water'}
foot={}
B={b['id']:b for b in S['berths']}
for b in S['berths']:
    for c in b['cells']: foot[(c[0],c[1])]=b['id']
def colok(x,z):
    col=C.get(f'{x},{z}')
    if col is None: return (x,z) in W  # not surveyed: trust plan water, checked later
    return col[61-y0] in OLD and all(s in OLD for s in col[61-y0:])
def tryit(b,Ln,Wn):
    x,z,dx,dz=b['x'],b['z'],b['dx'],b['dz']; sx,sz=-dz,dx
    absorbed=set()
    for u in range(0,Ln+2):
        for w in range(-Wn//2-1,Wn//2+1):
            c=(x+dx*u+sx*w,z+dz*u+sz*w)
            ring = u==0 or u==Ln+1 or w in (-Wn//2-1,Wn//2)
            o=foot.get(c)
            if o is not None and o!=b['id']:
                ob=B[o]
                if (ob['dx'],ob['dz'])!=(dx,dz): return None
                # stern on the same line
                if (ob['x']-x)*dx+(ob['z']-z)*dz!=0: return None
                absorbed.add(o)
            if not ring and o is None and c not in W: return None
            if not ring and not colok(*c) and o is None: return None
    # channel ahead
    for u in range(Ln+1,Ln+16):
        if (x+dx*u,z+dz*u) not in W: return None
    return absorbed
out=[]
for b in S['berths']:
    if b['L']<18: continue
    for Ln in (80,75,70,65,60):
        Wn=14 if Ln>=70 else 12
        a=tryit(b,Ln,Wn)
        if a is not None:
            col=C[f"{b['x']-b['dx']},{b['z']-b['dz']}"]
            q=any(s not in ('air','water') for s in col)
            out.append((b['id'],b['x'],b['z'],b['dx'],b['dz'],b['L'],Ln,len(a),q)); break
for o in sorted(out,key=lambda o:(-o[6],o[7])): print(o)
