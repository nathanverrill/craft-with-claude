"""The cube as it stands now (after synn0's landscape), read through the bridge."""
import pickle
CELLS = pickle.load(open('/private/tmp/claude-501/rwnow.pkl', 'rb'))
SOFTW = ('air', 'leaves', 'grass', 'flower', 'fern', 'bush', 'kelp', 'seagrass', 'vine', 'cane', 'litter',
         'dandelion', 'poppy', 'lily', 'log', 'wood', 'water')


def col(r, f):
    """(top solid y, water y or None)."""
    t = None
    w = None
    for u in range(60):
        b = CELLS.get((r, u, f))
        if b == 'water':
            w = u + 50
        elif b and not any(s in b for s in SOFTW):
            t = u + 50
    return t, w
